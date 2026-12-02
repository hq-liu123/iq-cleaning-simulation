"""按原始 MAT 核实两种筛选口径，生成标签对照索引和待复核块的最终输出。"""
import csv
import hashlib
from pathlib import Path
import shutil
import numpy as np
from scipy.io import loadmat

base = Path(__file__).resolve().parent
out = base / "实验结果"
review = out / "复核后结果"
review.mkdir(exist_ok=True)
def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def save(path, records):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w=csv.DictWriter(f,fieldnames=records[0])
        w.writeheader()
        w.writerows(records)

rows=read(out/"逐块判决.csv")
manifest={r["id"]:r for r in read(out/"输入清单.csv")}
details, final, oracle=[], [], []
for fid in dict.fromkeys(r["file"] for r in rows):
    src=base/"输入数据"/(fid+".mat")
    assert hashlib.sha256(src.read_bytes()).hexdigest()==manifest[fid]["sha256"]
    m=loadmat(src)
    b=int(m["blockSamples"].item())
    for r in (r for r in rows if r["file"]==fid):
        i=int(r["block"])-1
        start,stop=i*b,(i+1)*b
        x=m["iq"].ravel()[start:stop]
        assert (start,stop)==(int(r["start"]),int(r["stop"]))
        assert hashlib.sha256(x.tobytes()).hexdigest()==r["hash"]
        truth=int(m["labels"].ravel()[i])
        assert truth==int(r["truth"]) and truth in (0,1)
        label_action="保留" if truth else "剔除"
        oracle.append(dict(文件=fid,块号=i+1,起点=start,终点不含=stop,原始标签=truth,按标签处理=label_action))
        action=r["判决"]
        if action=="复核":
            extracted=loadmat(out/r["output"])
            assert np.array_equal(x,extracted["iq"].ravel())
            action=label_action
            details.append(dict(文件=fid,块号=i+1,原始标签=truth,真值复核=action,起点=start,终点不含=stop,采样核对="一致",原始得分=r["score"]))
        rel=""
        if action=="保留":
            rel=r["output"]
            dst=review/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(out/rel,dst)
            assert np.array_equal(loadmat(dst)["iq"].ravel(),x)
        final.append(dict(文件=fid,块号=i+1,起点=start,终点不含=stop,原始判决=r["判决"],最终处理=action,依据="原始MAT标签复核" if r["判决"]=="复核" else "原始算法判决",输出文件=rel))
save(review/"待复核块核对明细.csv",details)
save(review/"最终处理清单.csv",final)
save(out/"按真值标签筛选清单.csv",oracle)
print("核对总块数",len(oracle),"标签保留",sum(r["原始标签"] for r in oracle),"进入复核",len(details),"复核后保留",sum(r["最终处理"]=="保留" for r in final))

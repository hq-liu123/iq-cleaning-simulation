"""JavaDaima 分块清洗。运行方式见运行说明.txt。"""
import csv
import hashlib
import io
import json
import logging
import platform
import sys
import zipfile
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "运行依赖"), str(BASE / "CycloTorch")]
import numpy as np
import scipy
import torch
from scipy.io import loadmat, savemat
from cyclotorch.CSC_estimators import CSC_ACP

SEED = 20261201
TILE, WIN, HOP = 1024, 128, 64
OFFSETS = np.array([0, 2, 4, 8, 16, 24, 32])
OUT = BASE / "实验结果"
OUT.mkdir(exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler(BASE/"运行日志.txt", encoding="utf8"), logging.StreamHandler()])
log = logging.info

def digest(x):
    return hashlib.sha256(x).hexdigest()

def table(name, rows):
    with (OUT/name).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def input_files():
    archive_path = BASE.parent / "JavaDaima.zip"
    if archive_path.is_file():
        with zipfile.ZipFile(archive_path) as archive:
            for name in sorted(n for n in archive.namelist() if n.endswith(".mat")):
                yield name, archive.read(name)
        return
    with (OUT/"输入清单.csv").open(encoding="utf-8-sig", newline="") as stream:
        entries = list(csv.DictReader(stream))
    for entry in entries:
        data = (BASE/"输入数据"/(entry["canonical"]+".mat")).read_bytes()
        if digest(data) != entry["sha256"]:
            raise ValueError(f"输入文件摘要不符 {entry['id']}")
        yield entry["archive_path"], data

def read_records():
    records, manifest, seen = {}, [], {}
    src = BASE/"输入数据"
    src.mkdir(exist_ok=True)
    for index, (path, buf) in enumerate(input_files(), 1):
        fid = f"F{index:02}"
        file_hash = digest(buf)
        m = loadmat(io.BytesIO(buf))
        x = m["iq"].ravel()
        y = m["labels"].ravel()
        b = int(m["blockSamples"].item())
        fs = float(m["fs"].item())
        if (len(x)!=len(y)*b or b<TILE or not np.iscomplexobj(x) or not np.isfinite(x).all()
                or not np.isin(y, [0,1]).all() or fs<=0):
            raise ValueError(path)
        key = (digest(x.tobytes()), b, fs, tuple(y))
        orig = seen.setdefault(key, fid)
        if orig == fid:
            (src/f"{fid}.mat").write_bytes(buf)
            records[fid] = (x.reshape(-1,b), y, fs)
        manifest.append(dict(id=fid, canonical=orig, archive_path=path, sha256=file_hash,
                             fs=fs, block_samples=b, snr_db=float(m["snrDb"].item()), blocks=len(y)))
    table("输入清单.csv",manifest)
    return records

def spectrum(x, fs):
    t = torch.as_tensor(x.astype(np.complex64))
    alphas = torch.tensor(OFFSETS*fs/WIN,dtype=torch.float64)
    values = CSC_ACP(t,t,alphas,window_len=WIN,nfft=WIN,hop_len=HOP,window="hann",
                     fs=fs,convention="symmetric",device="cpu")
    return np.abs(np.fft.fftshift(values.numpy(),axes=1))

def features(x, fs):
    # 在每块取最多四个均匀分布的片段，首末片段覆盖两端。
    starts=np.linspace(0,len(x)-TILE,min(4,max(1,len(x)//TILE)),dtype=int)
    scores=[]
    for start in starts:
        amp=spectrum(x[start:start+TILE],fs)
        bins=np.arange(WIN)-WIN//2
        valid=np.abs(bins)[None,:]+OFFSETS[1:,None]/2 < WIN/2
        scores.append(amp[1:][valid].max()/max(amp[0].mean(),1e-30))
    return float(np.mean(np.abs(x)**2)),float(np.mean(scores))

def counts(rows, field):
    return [[sum(r["truth"]==y and r[field]==pred for r in rows)
             for pred in ("剔除","复核","保留")] for y in (0,1)]

def main():
    log("Python %s | NumPy %s | SciPy %s | PyTorch %s | %s",platform.python_version(),np.__version__,
        scipy.__version__,torch.__version__,CSC_ACP.__module__)
    torch.set_num_threads(1)
    records=read_records()
    rows=[]; cache={}
    for fid,(blocks,labels,fs) in records.items():
        for idx,(x,label) in enumerate(zip(blocks,labels),1):
            h=digest(x.tobytes())
            key=(h,fs)
            if key not in cache:
                cache[key]=features(x,fs)
            power,cyclic=cache[key]
            rows.append(dict(file=fid,block=idx,start=(idx-1)*len(x),stop=idx*len(x),fs=fs,
                             truth=int(label),hash=h,prefix=digest(x[:128].tobytes()),power=power,cyclic=cyclic))
        log("%s 完成 %d 块",fid,len(blocks))
    # 纯噪声按前128点分组。同前缀的不同长度记录也不会跨越标定与测试。
    unique={}
    for r in rows:
        key=(r["hash"],r["fs"])
        if key in unique and unique[key]["truth"]!=r["truth"]:
            raise ValueError("相同 IQ 标签冲突")
        unique.setdefault(key,r)
    groups=sorted({r["prefix"] for r in unique.values() if r["truth"]==0})
    selected=set(np.random.default_rng(SEED).choice(groups,size=100,replace=False))
    cal=[r for r in unique.values() if r["truth"]==0 and r["prefix"] in selected]
    scales={f:float(np.median([r[f] for r in cal])) for f in ("power","cyclic")}
    for r in rows:
        r["score"]=max(r[f]/scales[f] for f in scales)
        r["split"]="标定组" if r["prefix"] in selected else "测试组"
        r["primary"]=unique[(r["hash"],r["fs"])] is r
    limits={}
    for metric,field in [("score","判决"),("power","仅功率"),("cyclic","仅循环特征")]:
        lo,hi=np.quantile([r[metric] for r in cal],[.95,.99],method="higher").tolist()
        limits[metric]=[lo,hi]
        for r in rows:
            r[field]="剔除" if r[metric]<=lo else ("复核" if r[metric]<=hi else "保留")
    test=[r for r in unique.values() if r["split"]=="测试组"]
    assert not ({r["prefix"] for r in test} & selected)
    saved=0
    for r in rows:
        r["output"]=""
        if r["判决"]=="剔除": continue
        x=records[r["file"]][0][r["block"]-1]
        rel=Path("保留块")/r["file"]/f"block_{r['block']:05}.mat"
        path=OUT/rel;path.parent.mkdir(parents=True,exist_ok=True)
        savemat(path,dict(iq=x[:,None],fs=r["fs"],start=r["start"],stop=r["stop"],block=r["block"]))
        back=loadmat(path)
        assert np.array_equal(back["iq"].ravel(),x) and back["start"].item()==r["start"]
        r["output"]=rel.as_posix();saved+=1
    table("逐块判决.csv",rows)
    summary=dict(files=len(records),blocks=len(rows),unique=len(unique),cal=len(cal),test=len(test),
                 saved=saved,seed=SEED,scales=scales,limits=limits,
                 matrices={f:counts(test,f) for f in ["判决","仅功率","仅循环特征"]},
                 raw_counts=dict(Counter(r["判决"] for r in rows)),python=platform.python_version(),
                 torch=torch.__version__,numpy=np.__version__,scipy=scipy.__version__)
    (OUT/"汇总.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf8")
    log("独立文件 %d，测试去重块 %d，读回核验 %d 个保留文件；测试矩阵 %s",len(records),len(test),saved,summary["matrices"])
if __name__=="__main__":
    main()

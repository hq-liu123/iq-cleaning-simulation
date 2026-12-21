"""冻结模型后才在独立测试组计分。原方案与方案三对齐到同一 IQ 块。"""
import json,csv,hashlib
from signal_core import BASE,OLD,loadmat,torch,np,table,save_json
from prepare import manifest,CACHE
from train import counts
from adaptive import detect,OUT


def load_bundle():
    path=OUT/"方案三.pt"
    info=json.loads((OUT/"冻结记录.json").read_text("utf8"))
    if hashlib.sha256(path.read_bytes()).hexdigest()!=info["权重SHA256"]:
        raise ValueError("模型和冻结记录不一致")
    return torch.load(path,weights_only=True,map_location="cpu"),info

def run():
    saved,info=load_bundle()
    out=BASE/"独立测试"
    out.mkdir(exist_ok=True)
    predictions=[]
    for i,src,seed,split in manifest():
        if split!="test":continue
        with np.load(CACHE/f"{i:04}.npz") as data:
            assert str(data["src"])==src
            a,s=data["context"],data["score"]
            t,p=detect(saved,a,s)
            for j,decision in enumerate(p):
                predictions.append({"源文件":src,"块号":j+1,"循环谱得分":float(s[j]),"神经网络门限":float(t[j]),
                                    "方案三":int(decision),"SHA256":str(data["hashes"][j])})
    assert len(predictions)==1920
    table(out/"读标签前判决.csv",predictions)
    with (OLD/"清洗逐块记录.csv").open(encoding="utf-8-sig") as f:
        source={(r["源文件"],int(r["块号"])):r for r in csv.DictReader(f) if r["集合"]=="test"}
    assert len(source)==len(predictions)
    last_src=None
    for r in predictions:
        src,k=r["源文件"],r["块号"]
        if src!=last_src:
            labels=loadmat(OLD/src,variable_names=["labels"])["labels"].ravel()
            last_src=src
        ref=source[(src,k)]
        assert int(ref["真值"])==int(labels[k-1])
        r.update(真值=int(labels[k-1]),方案一=int(ref["判决"]=="保留"),信噪比组=int(ref["信噪比"]))
    table(out/"逐块核验.csv",predictions)
    rows=[]
    for db in ("全部",-16,-8,0,8):
        scope=[r for r in predictions if db=="全部" or r["信噪比组"]==db]
        for method in ("方案一","方案三"):
            rows.append(dict(分组=db,方法=method,**counts([r[method] for r in scope],[r["真值"] for r in scope])))
    table(out/"同组对照.csv",rows)
    passed=all(rows[1][key]>=val for key,val in info["启用要求"].items())
    save_json(out/"结果.json",{"模型":info["权重SHA256"],"通过":passed,"指标":rows})
    print("通过",passed)
    for item in rows:print(item)
if __name__=="__main__": run()


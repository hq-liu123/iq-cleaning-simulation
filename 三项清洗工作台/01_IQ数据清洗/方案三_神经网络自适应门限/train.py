"""方案三训练。只能读取训练与验证块的标签；测试留到 test_model.py。"""
import sys,platform,copy,hashlib
from signal_core import BASE,OLD,torch,np,loadmat,table,network,NAMES,save_json
from prepare import manifest,CACHE

SEED=20261214
PATH=BASE/"训练"
def data(part):
    if part not in {"train","validation"}:
        raise ValueError("训练阶段只可使用训练和验证文件")
    xx=[]; ss=[]; yy=[]
    for i,src,seed,split in manifest():
        if split!=part: continue
        with np.load(CACHE/f"{i:04}.npz") as z:
            assert str(z['src'])==src
            xx.append(z['context']);ss.append(z['score'])
        y=loadmat(OLD/src,variable_names=["labels"])["labels"].ravel()
        assert len(y)==32 and np.isin(y,[0,1]).all()
        yy.append(y)
    return tuple(torch.tensor(np.concatenate(v),dtype=torch.float32) for v in (xx,ss,yy))


def counts(pred,y):
    y=np.asarray(y).astype(bool)
    p=np.asarray(pred).astype(bool)
    tp,tn,fp,fn=[int(a.sum()) for a in (p&y,~p&~y,p&~y,~p&y)]
    return dict(块数=len(y),正确保留=tp,正确剔除=tn,误留噪声=fp,误删信号=fn,正确率=(tp+tn)/len(y),
                信号保留率=tp/(tp+fn) if tp+fn else None,噪声剔除率=tn/(tn+fp) if tn+fp else None,
                F1=2*tp/(2*tp+fn+fp) if 2*tp+fn+fp else None)

def main():
    PATH.mkdir(exist_ok=True)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    x,s,y=data("train")
    v,z,u=data("validation")
    print("训练及验证",x.shape,v.shape,flush=True)
    mu=x.mean(0)
    sigma=x.std(0).clamp(min=1e-4)
    x=((x-mu)/sigma).clamp(-5,5)
    v=((v-mu)/sigma).clamp(-5,5)
    model=network()
    opt=torch.optim.AdamW(model.parameters(),lr=0.004,weight_decay=0.003)
    lossfn=torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(2.))
    history=[]; best=float("inf"); chosen=None
    for epoch in range(1,101):
        model.train()
        for idx in torch.randperm(len(y)).split(256):
            opt.zero_grad(set_to_none=True)
            score=s[idx]-model(x[idx]).flatten()
            loss=lossfn(score,y[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),5)
            opt.step()
        model.eval()
        with torch.no_grad():
            tr=s-model(x).flatten()
            val=z-model(v).flatten()
            vl=float(lossfn(val,u))
            row={"轮次":epoch,"训练损失":float(lossfn(tr,y)),"验证损失":vl,"训练正确率":float(((tr>0)==y.bool()).float().mean()),**counts(val>0,u)}
            history.append(row)
            if vl<best:
                best=vl;chosen=(epoch,copy.deepcopy(model.state_dict()),val.clone())
        if epoch in [1,5,10,20,40,60,80,100]: print(epoch,round(vl,5),row["正确率"],flush=True)
    epoch,weights,margin=chosen
    # 验证集调一个统一的工作点，不从新文件的标签选参。
    points=[]
    for off in np.arange(-1.50,1.501,0.05):
        rec=counts(margin>float(off),u)
        points.append({"偏置":round(float(off),4),"代价":2*rec["误删信号"]+rec["误留噪声"],**rec})
    select=min(points,key=lambda r:(r["代价"],abs(r["偏置"])))
    off=select["偏置"]
    bundle={"mean":mu,"scale":sigma,"weights":weights,"offset":off,"epoch":epoch,"seed":SEED,"columns":NAMES}
    target=PATH/"scheme3.pt"
    torch.save(bundle,target)
    table(PATH/"逐轮训练.csv",history)
    table(PATH/"验证工作点.csv",points)
    model.load_state_dict(weights)
    with torch.no_grad():
        train=counts(s>model(x).flatten()+off,y)
    info={"随机种子":SEED,"Python":sys.version.split()[0],"torch":str(torch.__version__),"NumPy":np.__version__,"执行设备":"CPU",
          "训练":train,"验证":select,"最佳轮次":epoch,"总轮次":len(history),"参数数量":sum(p.numel() for p in model.parameters()),
          "网络":"20→32→16→1，SiLU","权重SHA256":hashlib.sha256(target.read_bytes()).hexdigest(),
          "代码SHA256":hashlib.sha256((BASE/"signal_core.py").read_bytes()).hexdigest(),
          "独立测试启用要求":{"正确率":0.94,"信号保留率":0.85,"噪声剔除率":0.90}}
    save_json(PATH/"训练摘要.json",info)
    print(info)
if __name__=="__main__":main()


"""面向未知接收机的候选模型。只依据训练集、验证集及模拟开发集选择工作点。"""
from train import data,counts,SEED
from signal_core import BASE,torch,np,table,save_json,network,hashlib,NAMES,infer
import copy,json
OUT=BASE/"模型"

def transform(a,mode):
    if mode=="relative":
        a=a.copy()
        k=[2,3,4,8,9,10,11,18,19]
        a[:,k]-=np.median(a[:,k],axis=0)
    return a

def detect(bundle,a,s):
    return infer(bundle,transform(a,bundle["mode"]),s)

def collect_for_training(dataset,mode):
    a,s,y=dataset
    x=torch.from_numpy(np.concatenate([transform(v.numpy(),mode) for v in a.split(32)]))
    return x,s,y

def aux(name):
    with np.load(BASE/("辅助_"+name+".npz")) as f:
        return tuple(torch.tensor(f[k],dtype=torch.float32) for k in ("context","score","y"))

def fit(mode,datasets):
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    raw,val,aug,dev=[collect_for_training(d,mode) for d in datasets]
    x,s,y=[torch.cat([d,e]) for d,e in zip(raw,aug)]
    v,z,u=val
    a,b,c=dev
    mu=x.mean(0);sd=x.std(0).clamp_min(1e-4)
    x,v,a=[((d-mu)/sd).clamp(-5,5) for d in (x,v,a)]
    model=network()
    opt=torch.optim.AdamW(model.parameters(),lr=0.003,weight_decay=.002)
    func=torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(2.0))
    history=[];best=1e9
    for epoch in range(1,81):
        model.train()
        for idx in torch.randperm(len(y)).split(256):
            opt.zero_grad(set_to_none=True)
            loss=func(s[idx]-model(x[idx]).flatten(),y[idx])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),5.)
            opt.step()
        model.eval()
        with torch.no_grad():
            tr=s-model(x).flatten()
            vt=z-model(v).flatten()
            at=b-model(a).flatten()
            loss0=float(func(vt,u));loss1=float(func(at,c))
            loss=.75*loss0+.25*loss1
            history.append(dict(轮次=epoch,训练损失=float(func(tr,y)),验证损失=loss0,模拟开发损失=loss1,
                                综合损失=loss,训练正确率=float(((tr>0)==y.bool()).float().mean()),**counts(vt>0,u)))
            if loss<best:
                best=loss
                pick=(epoch,copy.deepcopy(model.state_dict()),tr,vt,at)
    epoch,weights,tr,vt,at=pick
    points=[]
    for off in np.arange(-2.,1.501,.05).round(4):
        off=float(off)
        rec=counts(vt>off,u)
        extra=counts(at>off,c)
        cost=(rec["误留噪声"]+2*rec["误删信号"])/len(u)+.35*(extra["误留噪声"]+2*extra["误删信号"])/len(c)
        points.append(dict(偏置=off,代价=cost,**rec,模拟开发正确率=extra['正确率'],模拟开发噪声剔除率=extra['噪声剔除率']))
    preferred=[r for r in points if r['信号保留率']>=.92 and r['噪声剔除率']>=.95]
    choice=min(preferred or points,key=lambda r:r['代价'])
    offset=choice["偏置"]
    bundle={"mean":mu,"scale":sd,"weights":weights,"offset":offset,"epoch":epoch,"seed":SEED,"columns":NAMES,"mode":mode}
    table(OUT/(mode+"_训练.csv"),history)
    table(OUT/(mode+"_工作点.csv"),points)
    torch.save(bundle,OUT/(mode+".pt"))
    summary={"模式":mode,"轮次":epoch,"原始训练":counts(tr[:len(raw[2])]>offset,raw[2]),"训练含增强":counts(tr>offset,y),
             "验证":choice,"增强开发集":counts(at>offset,c),"满足验证偏好":bool(preferred)}
    print(summary,flush=True)
    return summary

def main():
    OUT.mkdir(exist_ok=True)
    datasets=[data("train"),data("validation"),aux("train"),aux("dev")]
    info=[fit(k,datasets) for k in ("augmented","relative")]
    best=min(info,key=lambda x:(not x["满足验证偏好"],x["验证"]["代价"]))
    final=OUT/"方案三.pt"
    final.write_bytes((OUT/(best["模式"]+".pt")).read_bytes())
    ck=aux("check")
    noise={}
    for mode in ("baseline","augmented","relative"):
        path=BASE/"训练/scheme3.pt" if mode=="baseline" else OUT/(mode+".pt")
        bundle=torch.load(path,map_location="cpu",weights_only=True)
        bundle["mode"]=mode
        a,s,y=ck
        keep=np.concatenate([detect(bundle,x.numpy(),q.numpy())[1] for x,q in zip(a.split(32),s.split(32))])
        noise[mode]=counts(keep,y)
    summary={"候选":info,"选用":best,"压力核查":noise,"权重SHA256":hashlib.sha256(final.read_bytes()).hexdigest(),
             "启用要求":json.loads((BASE/"训练/训练摘要.json").read_text("utf8"))["独立测试启用要求"]}
    save_json(OUT/"冻结记录.json",summary)
    print("选用",best["模式"],"压力核查",noise)
if __name__=="__main__":
    main()


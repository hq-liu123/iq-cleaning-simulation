from refine import *
from scipy.optimize import minimize
from scipy.special import expit
import time
def select(v,ids):return {k:x[ids] for k,x in v.items()}
def fit(Z,y,l2):
    # 使用非负系数保证辅助证据增强时不反向压低分数。保留原判决余量的正系数。
    def fun(t):
        s=Z@t[:-1]+t[-1]
        err=expit(s)-y
        f=np.logaddexp(0,s*(1-2*y)).sum()+l2*(t[:-1]@t[:-1])/2
        g=np.r_[Z.T@err+l2*t[:-1],err.sum()]
        return f,g
    res=minimize(fun,np.zeros(Z.shape[1]+1),jac=True,method='L-BFGS-B',bounds=[(.6,None)]+[(0,None)]*(Z.shape[1]-1)+[(None,None)])
    assert res.success,res
    return res.x[:-1],res.x[-1]
def train():
    rows=readcsv(BASE/'输入划分.csv')
    orig,_=load_bundle()
    nets={l:{} for l in [.2,1.,5.,20.]}
    val={l:[] for l in nets}
    start=time.monotonic()
    count=[0,0]
    for n in sorted(set(int(r['块长']) for r in rows)):
        zlist=[];labels=[];spl=[];folds=[];ctx=[];margins=[]
        for i,r in enumerate(rows):
            if r['划分'] not in ('train','validation') or int(r['块长'])!=n:continue
            src=OLD/r['文件']
            x,fs=source_iq(src)
            with np.load(BASE/'特征缓存'/f'{i:04}.npz') as zz:
                assert str(zz['src'])==r['文件'] and all(sha(b)==h for b,h in zip(x,zz['hashes']))
                a,s=zz['context'],zz['score']
            y=loadmat(src,variable_names=['labels'])['labels'].ravel().astype(float)
            zlist.append(describe(x));labels.extend(y);folds.extend([int(r['主种子'])%2]*len(y))
            spl.extend([r['划分']=='train']*len(y));ctx.append(a);margins.extend(s-detect(orig,a,s)[0]);del x
        desc={k:np.vstack([z[k] for z in zlist]) for k in zlist[0]}
        ft=np.vstack(ctx);y=np.array(labels);fold=np.array(folds);tr=np.array(spl);vl=~tr;m=np.array(margins)
        count[0]+=int(tr.sum());count[1]+=int(vl.sum())
        D=None
        for group in [0,1]:
            a=tr&(fold!=group);b=tr&(fold==group)
            local=trainbank(select(desc,a),y[a])
            vv=matrix(m[b],ft[b],select(desc,b),local)
            if D is None:D=np.zeros((len(y),vv.shape[1]))
            D[b]=vv
        full=trainbank(select(desc,tr),y[tr])
        D[vl]=matrix(m[vl],ft[vl],select(desc,vl),full)
        for l,net in nets.items():
            beta,bias=fit(D[tr],y[tr],l)
            for k,v in {**full,'beta':beta,'bias':bias,'fs':fs}.items():net[f'{n}_{k}']=v
            val[l].extend(np.column_stack((D[vl]@beta+bias,y[vl],m[vl])).tolist())
            if l==1.0:
                v=D[vl]@beta+bias
                print('块长',n,'验证样本',len(v),'误删',sum((v<=0)&(y[vl]==1)),'误留',sum((v>0)&(y[vl]==0)),'系数',beta.round(2),'秒',round(time.monotonic()-start,1),flush=True)
    assert count==[8960,1920]
    tests=[]
    for l,array in val.items():
        v,y,m=np.array(array).T
        for offset in np.arange(-2,2.01,.25):
            fn=int(sum((v<=offset)&(y==1)));fp=int(sum((v>offset)&(y==0)))
            tests.append(dict(正则=l,偏置=float(offset),误删=fn,误留=fp,准确率=1-(fp+fn)/len(y),代价=fp+1.5*fn))
    table(MD/'历史验证集选型.csv',tests)
    choice=min(tests,key=lambda r:(r['代价'],abs(r['偏置']),abs(r['正则']-1)))
    net=nets[choice['正则']]
    net['offset']=choice['偏置']
    path=MD/'增强校准.npz'
    np.savez_compressed(path,**net)
    print('验证集选型',choice,'样本',count,flush=True)
    save_json(MD/'冻结记录.json',dict(基础权重=digest(BASE/'模型/方案三.pt'),增强权重=digest(path),学习文件=digest(Path(__file__)),推理文件=digest(OUT/'代码/refine.py'),训练样本=count[0],验证样本=count[1],选择=choice,选择规则='以验证集误留数 + 1.5 倍误删数最小为准，同分优先偏置接近零、正则系数接近1',盲测种子起点=[927110000,927210000,927310000],目标='逐块整体准确率严格大于 97%，全部数据纳入分母'))
if __name__=='__main__':train()

"""方案三的仿真增强版。加载时只接收 IQ 和原始采样信息，不使用文件名、数据块序号或标签。"""
import os,sys,csv,json,hashlib
from pathlib import Path
for v in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[v]='1'
OUT=Path(__file__).resolve().parents[1]
BASE=OUT.parent
sys.path.insert(0,str(BASE))
from signal_core import np,OLD,fft,source_iq,loadmat,features,table,save_json,sha
from test_model import load_bundle
from adaptive import detect
MD=OUT/'模型'
def digest(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def readj(p):return json.loads(p.read_text('utf8'))
def readcsv(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def groupmean(a,k):
    idx=np.arange(k+1)*a.shape[1]//k
    return np.add.reduceat(a,idx[:-1],axis=1)/np.diff(idx),np.diff(idx)
def describe(blocks):
    n=blocks.shape[1]
    fq=[];tm=[];raw=[]
    for i in range(0,len(blocks),4):
        y=blocks[i:i+4].astype(np.complex128)
        y-=y.mean(1,keepdims=True)
        y/=np.sqrt((np.abs(y)**2).mean(1,keepdims=True))
        if n<=4096:raw.append(y)
        t,w=groupmean(np.abs(y)**2,64)
        q,v=groupmean(np.abs(fft(y,axis=1)[:,1:])**2/n,256)
        tm.append((t-1)*np.sqrt(w))
        fq.append((q*(n-1)/n-1)*np.sqrt(v))
    return dict(t=np.vstack(tm),q=np.vstack(fq),x=np.vstack(raw) if raw else np.empty((len(blocks),0)))
def trainbank(desc,labels):
    pos=labels==1
    bank={}
    for k in ['t','q']:
        v=desc[k][pos].mean(0)-desc[k][~pos].mean(0)
        bank[k]=v/max(np.linalg.norm(v),1e-12)
    x=desc['x'][pos]
    if x.shape[1]:
        gram=x@x.conj().T
        l,u=np.linalg.eigh(gram)
        # 仅由训练集含信号块学习正交方向，使用投影的模平方消除整体相位影响。
        bank['basis']=x.conj().T@u[:,-48:][:,::-1]/np.sqrt(l[-48:][::-1].clip(min=1e-10))
    return bank
def project(desc,bank):
    z=[desc[k]@bank[k] for k in ['t','q']]
    if 'basis' in bank:
        e=np.abs(desc['x']@bank['basis'])**2
        for d in [1,4,16,48]:
            z.append((e[:,:d].sum(1)-d)/np.sqrt(d))
    return np.stack(z,1)
def matrix(margin,ctx,desc,bank):
    proj=project(desc,bank)
    # 单调压缩避免少数极强信号主导拟合。前两列分别是已有判决余量和相对功率。
    return np.column_stack([np.arcsinh(margin/2),ctx[:,0],np.arcsinh(proj/2)])
def selectbank(net,n,fs):
    return {k.split('_',1)[1]:v for k,v in net.items() if k.startswith(str(n)+'_')} if str(n)+'_fs' in net and float(net[str(n)+'_fs'])==fs else {}
def load_v2():
    netfile=MD/'增强校准.npz'
    spec=readj(MD/'冻结记录.json')
    assert digest(netfile)==spec['增强权重'] and digest(BASE/'模型/方案三.pt')==spec['基础权重']
    with np.load(netfile,allow_pickle=False) as data: net={k:data[k] for k in data.files}
    return load_bundle()[0],net
def scoreblocks(bundle,net,blocks,fs):
    a,s=features(blocks,fs)
    t0,p0=detect(bundle,a,s)
    b=selectbank(net,blocks.shape[1],fs)
    if not b: return s,t0,t0.copy(),False
    d=matrix(s-t0,a,describe(blocks),b)
    # 对旧余量作单调变换后与辅助能量特征一起进行逻辑回归。
    # 令线性得分 = 0，反解得到 S 的新门限。保留 S > T 形式。
    threshold=t0+2*np.sinh(np.clip(-(d[:,1:]@b['beta'][1:]+b['bias']-float(net['offset']))/b['beta'][0],-12,12))
    assert np.array_equal(s>threshold,d@b['beta']+b['bias']>float(net['offset']))
    return s,t0,threshold,True

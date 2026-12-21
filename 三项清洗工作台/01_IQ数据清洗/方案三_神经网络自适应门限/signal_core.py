"""方案三的特征和门限网络。输入只包含 IQ、块长和采样率。"""
import csv
import json
import hashlib
import sys
from pathlib import Path

BASE=Path(__file__).resolve().parent
PROJECT=BASE.parent
REF=PROJECT/'第一轮数据清洗仿真实验'
OLD=PROJECT/'方案一_高价值合成IQ训练数据'
sys.path[:0]=[str(REF/'运行依赖'),str(REF/'CycloTorch')]
import numpy as np
import torch
from scipy.fft import fft
from scipy.io import loadmat
from cyclotorch.CSC_estimators import CSC_ACP

torch.set_num_threads(1)
OFFSETS=np.array([0,2,4,8,16,24,32])
VALID=np.abs(np.arange(128)-64)[None,:]+OFFSETS[1:,None]/2<64
NAMES=["相对功率","相对功率校正","频谱峰值","频谱不平坦度","谱熵差","短时峰值4","短时峰值16","时间起伏16","频带峰值4","频带峰值16","频带峰值64","频带峰值256","相对谱峰","相对不平坦度","相对谱熵差","相对短时峰","相对频带峰","相对频带偏差","幅度峰均比","幅度四阶矩"]

def sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()


def save_json(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8")


def table(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def source_iq(path,fs=None,block=None):
    # 明确指定可读取的变量，训练标签和其他文件元数据不进入输入。
    a=loadmat(path,variable_names=["iq","IQ","fs","Fs","fs_hz","blockSamples","frame_samples"])
    x=np.asarray(a.get("iq",a.get("IQ"))).squeeze()
    if fs is None:
        fs=next((a[k].item() for k in ("fs","Fs","fs_hz") if k in a),None)
    if block is None:
        block=next((a[k].item() for k in ("blockSamples","frame_samples") if k in a),None)
    if x.ndim!=1 or not np.iscomplexobj(x) or not np.isfinite(x).all():
        raise ValueError("需要一维有限的复数 iq 或 IQ")
    if fs is None or not np.isfinite(fs) or fs<=0:
        raise ValueError("请指定正确的采样率 --fs")
    if block is None or int(block)!=block or block<1024:
        raise ValueError("需要原始分块长度，至少 1024 点，可使用 --block 指定")
    if len(x)%int(block) or x.size==0:
        raise ValueError("无法整除原始块长，未丢弃尾部。请核查数据和块长。")
    return x.reshape(-1,int(block)),float(fs)


def cyclic_score(x,fs):
    starts=np.linspace(0,len(x)-1024,min(4,len(x)//1024),dtype=int)
    vals=[]
    alphas=torch.tensor(OFFSETS*fs/128,dtype=torch.float64)
    for start in starts:
        t=torch.as_tensor(x[start:start+1024].astype(np.complex64))
        c=CSC_ACP(t,t,alphas,window_len=128,nfft=128,hop_len=64,window="hann",
                  fs=fs,convention="symmetric",device="cpu")
        v=np.abs(np.fft.fftshift(c.numpy(),axes=1))
        vals.append(v[1:][VALID].max()/max(float(v[0].mean()),1e-30))
    return float(np.mean(vals))


def _partition(x,k):
    n=len(x)
    idx=np.arange(k+1)*n//k
    return np.add.reduceat(x,idx[:-1])/np.diff(idx)


def features(x,fs):
    """按文件计算。相对量基准来自同一文件的未标注混合块，绝不跨文件。"""
    m,n=x.shape
    a=[]; cyc=[]; bands=[]
    for block in x:
        # 特征计算时去掉采集器直流偏置，磁盘中保留原始复数。
        y=block.astype(np.complex128)
        y-=y.mean()
        e=(y.real*y.real+y.imag*y.imag)
        p=e.mean()
        if p<=0 or not np.isfinite(p):
            raise ValueError("存在零方差块或数值溢出，请检查源数据")
        y/=np.sqrt(p)
        e/=p
        cyc.append(cyclic_score(y,fs))
        q=np.abs(fft(y)[1:])**2
        q/=q.mean()
        logq=np.log(np.maximum(q,1e-15))
        t4,t16=(_partition(e,k) for k in (4,16))
        f=[_partition(q,k) for k in (4,16,64,256)]
        bands.append(f[2])
        a.append([np.log(p),q.max(),-logq.mean(),(q*logq).mean(),
                  t4.max(),t16.max(),t16.std(),*(v.max() for v in f),e.max(),(e**2).mean()])
    a=np.array(a)
    bands=np.array(bands)
    # 各统计量同时利用无量纲形状和文件内变化量，压缩极端峰值。
    diff=a-np.median(a,axis=0)
    rel=(a[:,0]-np.quantile(a[:,0],0.25))
    scale=np.sqrt(n)
    z=bands/np.maximum(np.median(bands,axis=0),1e-10)
    columns=[rel*scale,rel, a[:,1]-np.log(n),a[:,2],a[:,3],
             (a[:,4]-1)*scale/2,(a[:,5]-1)*scale/4,a[:,6]*scale/4]
    columns.extend((a[:,j]-1)*np.sqrt(n/k) for j,k in enumerate((4,16,64,256),7))
    columns.extend([diff[:,1],diff[:,2]*scale,diff[:,3]*scale,diff[:,5]*scale/4,
                    (z.max(axis=1)-1)*scale/8,z.std(axis=1)*scale/8,
                    a[:,11]-np.log(n), a[:,12]])
    result=np.arcsinh(np.stack(columns,axis=1)).astype(np.float32)
    assert result.shape==(m,len(NAMES)) and np.isfinite(result).all() and np.isfinite(cyc).all()
    return result,np.log(np.maximum(cyc,1e-8)).astype(np.float32)


def network():
    nn=torch.nn
    return nn.Sequential(nn.Linear(len(NAMES),32),nn.SiLU(),nn.Linear(32,16),
                         nn.SiLU(),nn.Linear(16,1))


def infer(bundle,context,score):
    model=network()
    model.load_state_dict(bundle["weights"])
    model.eval()
    inputs=((torch.from_numpy(context)-bundle["mean"])/bundle["scale"]).clamp(-5,5)
    with torch.no_grad():
        threshold=model(inputs).flatten().numpy()+bundle["offset"]
    if not np.isfinite(threshold).all(): raise ValueError("非法门限")
    return threshold,score>threshold


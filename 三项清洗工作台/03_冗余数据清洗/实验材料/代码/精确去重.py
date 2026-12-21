"""按复数序列去重。先找指纹候选，再从来源重读并逐元素核对。"""
from pathlib import Path
from collections import defaultdict
import hashlib
import numpy as np
from scipy.io import loadmat,savemat
def vector(v):
    x=np.asarray(v).squeeze()
    if x.ndim!=1 or len(x)==0 or x.dtype.kind!='c' or x.dtype.itemsize>16 or not np.isfinite(x).all():
        raise ValueError('需要有限的一维复数 IQ 序列，支持 complex64/complex128')
    return x
def normalized(x):
    # complex64 到 complex128 为无损扩展，统一字节序、行列方向与浮点正负零。
    z=vector(x).astype('<c16',order='C',copy=True)
    a=z.view('<f8')
    a[a==0]=0.
    return z
def fingerprint(z):return hashlib.sha256(z.tobytes()).hexdigest()
class Unique:
    def __init__(self):
        self.bank=defaultdict(list)
        self.ids=set()
        self.hits=0
    def add(self,sid,fs,x,reload):
        if sid in self.ids:raise ValueError('重复的记录 ID '+sid)
        self.ids.add(sid)
        fs=float(fs)
        if not np.isfinite(fs) or fs<=0:raise ValueError('采样率未知或无效，不能自动去重')
        z=normalized(x);h=fingerprint(z)
        key=(fs,z.size,h)
        for prior,restore in self.bank[key]:
            candidate=normalized(restore())
            if np.array_equal(z,candidate):
                self.hits+=1
                return prior,h
        self.bank[key].append((sid,reload))
        return sid,h
def readblocks(path):
    keys=['iq','IQ','fs','Fs','fs_hz','frame_samples','blockSamples','start','stop','block']
    d=loadmat(path,variable_names=keys)
    x=vector(d.get('iq',d.get('IQ')))
    fs=next((float(d[k].item()) for k in ['fs','Fs','fs_hz'] if k in d),None)
    n=next((float(d[k].item()) for k in ['blockSamples','frame_samples'] if k in d),None)
    if fs is None or not np.isfinite(fs) or fs<=0 or n is None or n<1 or not n.is_integer() or len(x)%int(n):raise ValueError(str(path)+' 采样率或块长无效')
    start=int(d['start'].item()) if 'start' in d else 0
    if 'stop' in d and int(d['stop'].item())!=start+len(x):raise ValueError(str(path)+' 采样范围不符')
    first=int(d['block'].item()) if 'block' in d else 1
    return x.reshape(-1,int(n)),fs,start,first
def writeblock(p,b,fs,start,block):
    p.parent.mkdir(exist_ok=True,parents=True)
    savemat(p,dict(iq=b[:,None],fs=fs,block=block,start=start,stop=start+len(b),blockSamples=len(b)))
    y,rate,offset,first=readblocks(p)
    if y.shape!=(1,len(b)) or b.dtype!=y.dtype or y[0].tobytes()!=b.tobytes() or rate!=fs or offset!=start or first!=block:
        raise ValueError('输出回读不符 '+str(p))

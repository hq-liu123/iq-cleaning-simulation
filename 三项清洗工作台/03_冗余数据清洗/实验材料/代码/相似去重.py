"""两个独立结果。输入只有复数采样和采样率。先精确排重，再在同采样率、同点数内查找相似副本。"""
from collections import defaultdict
from functools import lru_cache
import numpy as np
from 精确去重 import Unique,vector
WIDTH=160
LIMITS=dict(候选分数=0.28,最多候选=8,最大错位点数=16,最低相关=0.985,最低分段相关=0.945,弱变化相关=0.65,局部残差占比=0.36,最少点数=512)
@lru_cache(maxsize=32)
def bins(n):return np.linspace(0,n-2,WIDTH,dtype=int)
def signature(x):
    if len(x)<LIMITS['最少点数']:return np.zeros(WIDTH,'f')
    # 相邻频点幅度对比，抵消整体增益和相位。低信息量指纹不直接用于删除。
    z=np.abs(np.fft.fft(x.astype('complex128')))
    i=bins(len(x));a=z[i];b=z[i+1]
    v=(a-b)/(a+b+np.max(z)*1.e-10+1.e-90)
    return (v/max(np.linalg.norm(v),1.e-12)).astype('f')
def norm2(x):return np.vdot(x,x).real
def similarity(x,y):
    n=norm2(x)*norm2(y)
    return float(min(abs(np.vdot(x,y))/np.sqrt(n),1.)) if n>0 else 0.
def compare(a,b):
    x=np.asarray(a,dtype='complex128'); y=np.asarray(b,dtype='complex128')
    if x.size!=y.size or len(x)<LIMITS['最少点数']:return None
    n=x.size
    m=LIMITS['最大错位点数']
    c=np.abs(np.fft.ifft(np.fft.fft(y)*np.conj(np.fft.fft(x))))
    lag=int(np.argmax(np.r_[c[-m:],c[:m+1]]))-m
    if lag>0:x,y=x[:-lag],y[lag:]
    if lag<0:x,y=x[-lag:],y[:lag]
    rho=similarity(x,y)
    if rho<LIMITS['最低相关']:return None
    # 只在相似性检验中补偿一个常数复增益。始终输出未校正的首份 IQ。
    scale=np.vdot(x,y)/norm2(x)
    a=x*scale; e=np.abs(y-a)**2;energy=e.sum()
    if energy>1e-13*norm2(y):
        # 防止少数新写入的点被整段平均掩盖。
        if np.partition(e,-8)[-8:].sum()>LIMITS['局部残差占比']*energy:return None
    elif energy>0:
        # 保留仅少量采样点发生的微改写，包括浮点微差。
        if lag==0 and np.count_nonzero(x!=y)<=max(8,n//100):return None
    k=(len(x)//8)*8
    xa=x[:k].reshape(8,-1);yb=y[:k].reshape(8,-1)
    xp=np.sum(abs(xa)**2,axis=1);yp=np.sum(abs(yb)**2,axis=1)
    use=(xp>xp.mean()*.25)|(yp>yp.mean()*.25)
    part=abs(np.sum(np.conj(xa)*yb,axis=1))/np.sqrt(np.maximum(xp*yp,1e-180))
    if use.sum()<3 or np.min(part[use])<LIMITS['最低分段相关']:return None
    # 独立接收同一载波/码序列可能高度相关。检查局部细节中是否仍有相同的采样变化。
    phase=np.angle(np.vdot(a[:-1],a[1:])+np.vdot(y[:-1],y[1:]))
    z=np.exp(1j*phase)
    da=a[1:]-z*a[:-1];db=y[1:]-z*y[:-1]
    w=abs(da)**2+abs(db)**2
    ix=np.argpartition(w,len(w)//2)[:len(w)//2]
    fine=similarity(da[ix],db[ix])
    if energy>1.e-11*norm2(y) and fine<LIMITS['弱变化相关']:return None
    # 单一载波的信息量不足以辨别采集次数。
    if w.mean()<1e-10*(norm2(y)/len(y)):return None
    return (round(rho,8),lag,round(fine,8))
def detect(rates,fetch):
    """原始块按序编号。只比较之前保留的代表块，避免连续相似造成逐步漂移。"""
    group=defaultdict(list);u=Unique()
    n=len(rates);sk=np.zeros((n,WIDTH),np.float32)
    base=np.arange(n);details={}
    for i,fs in enumerate(rates):
        x=vector(fetch(i))
        prior,_=u.add(i,fs,x,lambda i=i:fetch(i))
        base[i]=prior
        if prior!=i:continue
        if len(x)>=LIMITS['最少点数']:
            sk[i]=signature(x);group[float(fs),len(x)].append(i)
    selected=base.copy()
    for ids in group.values():
        if len(ids)<2:continue
        ids=np.asarray(ids)
        bank=sk[ids]
        for s in range(0,len(ids),256):
            end=min(s+256,len(ids))
            matrix=bank[s:end] @ bank[:end].T
            for j,score in enumerate(matrix,s):
                if not j:continue
                i=ids[j]
                col=np.flatnonzero(score[:j]>=LIMITS['候选分数'])
                if not len(col):continue
                col=col[selected[ids[col]]==ids[col]]
                if not len(col):continue
                top=col[np.argsort(-score[col],kind='stable')[:LIMITS['最多候选']]]
                b=fetch(i)
                for hit in top:
                    prior=ids[hit]
                    metrics=compare(fetch(prior),b)
                    if metrics is not None:
                        selected[i]=prior;details[int(i)]=metrics;break
    for i in np.flatnonzero(base!=np.arange(n)):
        selected[i]=selected[base[i]]
    assert np.all(selected[selected]==selected) and np.all(selected<=np.arange(n))
    return base,selected,details

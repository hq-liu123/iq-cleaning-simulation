"""只产生数据和来源真值，不依赖判重程序。每一批独立处理，不跨批次配对。"""
from 基础 import *
import numpy as np
from 精确去重 import readblocks
N=1024;SEEDS=[418392,712613,120904]
def fourth():
    """第四轮保留的含信号块中取非重叠窗口。每批使用互不相交的来源文件。"""
    p=ROUND/'最终结果'
    pools=[[],[],[]]
    for a in read(p/'唯一块清单.csv'):
        if a['真实标签']!='含信号':continue
        b=int(a['样本ID'][1])-1
        arr,fs,_,_=readblocks(p/a['MAT相对路径'])
        z=arr[0];num=min(28,len(z)//N)
        for t in np.linspace(0,len(z)-N,num,dtype=int):
            x=z[t:t+N].astype(np.complex64)
            if np.isfinite(x).all() and np.std(x)>1e-10:
                pools[b].append((x,fs,a['样本ID'],int(t)))
    print('来源可选窗口',list(map(len,pools)),flush=True)
    return pools
def simulate(batch,seed,pool):
    r=np.random.default_rng(seed)
    def noise():return (r.standard_normal(N)+1j*r.standard_normal(N))/np.sqrt(2)
    def norm(x):return x/np.sqrt(np.mean(abs(x)**2))
    def symbols():return r.choice([1,-1,1j,-1j],N//8).repeat(8)
    t=np.arange(N);freq=[48000.,96000.,128000.,192000.,256000.,512000.]
    def wave(kind):
        carrier=np.exp(2j*np.pi*(r.uniform(-.25,.25)*t+r.random()))
        if kind==0:s=symbols()*carrier
        elif kind==1:s=carrier*np.exp(1j*np.cumsum(r.standard_normal(N)*.09))
        elif kind==2:s=carrier*np.exp(1j*np.pi*r.uniform(.03,.28)*t**2/N)
        elif kind==3:s=np.fft.ifft(np.where(abs(np.fft.fftfreq(N))<r.uniform(.06,.35),noise(),0))*carrier
        else:s=carrier*np.repeat(r.choice([0.05,1],N//32),32)
        return norm(s)+noise()*10**(-r.uniform(-8,22)/20)
    source=DATA/f'IQ批次{batch}';source.mkdir(exist_ok=True)
    block=np.lib.format.open_memmap(source/'IQ.npy','w+',np.complex64,(20000,N))
    rates=np.zeros(len(block));order=r.permutation(len(block))
    real_ids=r.choice(8000,2000,replace=False)
    samples={j:pool[k] for j,k in zip(real_ids,r.choice(len(pool),len(real_ids),replace=False))}
    refs=[]; base=['相同副本','增益与相位','轻微移位','量化再存','轻度加噪','混合变换','较强加噪','错位与较强加噪']
    tests=['采样率不同','局部改写','同符号独立采集','同载波独立采集']
    for j in range(10000):
        fs=float(r.choice(freq));sid='';start='';snr='';shift=0
        if j in samples:
            a,fs,sid,start=samples[j];origin='第四轮切片'
        else:
            a=wave(j%5);origin='新合成'
        secondfs=fs
        if j<8000:
            kind=j%8;group=base[kind];b=a.copy()
            if kind in (1,5,7):b=b*(r.uniform(.35,2.6)*np.exp(1j*r.uniform(-np.pi,np.pi)))
            if kind in (2,5,7):
                shift=int(r.integers(1,17)*r.choice([1,-1]))
                b=np.roll(b,shift)
                if shift>0:b[:shift]=0
                else:b[shift:]=0
            if kind==3:
                k=2**r.integers(7,13)/np.max(abs(b));b=(np.round(k*b.real)+1j*np.round(k*b.imag))/k
            if kind in (4,5,6,7):
                snr=r.uniform(28,42) if kind in (4,5) else r.uniform(14,26)
                b=b+np.sqrt(np.mean(abs(b)**2))*10**(-snr/20)*noise()
        else:
            kind=j%4;group=tests[kind]
            if kind==0: b=a.copy();secondfs=fs*1.25
            elif kind==1:
                b=a.copy();u=int(r.integers(0,N-8));length=int(r.choice([1,2,4,8]))
                b[u:u+length]+=.1*noise()[:length]
            else:
                clean=symbols() if kind==2 else np.exp(2j*np.pi*r.uniform(-.4,.4)*t)
                level=10**(-r.uniform(20,36)/20)
                a=clean+level*noise();b=clean+level*noise()
        i1,i2=order[2*j:2*j+2]
        block[i1]=a;block[i2]=b;rates[i1]=fs;rates[i2]=secondfs
        for ix,side in [(i1,'A'),(i2,'B')]:
            root=min(i1,i2) if j<8000 else ix
            refs.append(dict(行=int(ix),组=group,来源=origin,配对号=j,分支=side,应保留行=int(root),真重复=int(root!=ix),第四轮来源=sid,切片起点=start,附加信噪比dB=snr,偏移点数=shift))
    block.flush();del block
    np.save(source/'采样率.npy',rates)
    sheet(source/'参考.csv',sorted(refs,key=lambda q:q['行']))
    return dict(批次=batch,种子=seed,块数=len(rates),块长=N,输入=sha(source/'IQ.npy'),采样率=sha(source/'采样率.npy'),真值=sha(source/'参考.csv'))
if __name__=='__main__':
    pools=fourth();batches=[]
    for k,n in enumerate(SEEDS,1):
        batches.append(simulate(k,n,pools[k-1]))
        print(k,flush=True)
    save(DATA/'IQ生成记录.json',batches)

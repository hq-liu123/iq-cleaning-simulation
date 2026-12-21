"""额外训练样本及独立压力测试。只在开发环节使用，没有读入真实采集的样本。"""
from signal_core import BASE,np,features,table,save_json
from scipy.signal import lfilter

def simulate(seed, n, noise_kind, only_noise=False):
    r=np.random.default_rng(seed)
    shape=(32,n)
    white=(r.standard_normal(shape)+1j*r.standard_normal(shape))/np.sqrt(2)
    if noise_kind==0:
        x=white
    elif noise_kind==1:
        x=lfilter([1,r.uniform(.04,.65)],[1],white,axis=1)
    elif noise_kind==2:
        x=white-r.uniform(.03,.43)*np.roll(white,1,axis=1)
    else:
        x=lfilter([1],[1,-r.uniform(.40,.82)],white,axis=1)
    x*=r.uniform(.05,4)
    p=np.mean(abs(x)**2)
    y=np.zeros(len(x),dtype=np.int32)
    if not only_noise:
        for j in r.choice(len(x),size=r.integers(6,17),replace=False):
            length=int(n*r.uniform(.14,1))
            offset=r.integers(0,n-length+1)
            symbols=r.choice([1,1j,-1,-1j],size=length//2+1)
            tone=np.exp(1j*2*np.pi*r.uniform(-.47,.47)*np.arange(length))
            s=tone if j%2 else np.repeat(symbols,r.choice([2,4,8,16]))[:length]*tone
            x[j,offset:offset+length]+=s*np.sqrt(p*10**(r.uniform(-8,14)/10))
            y[j]=1
    # 模拟量化及少量增益变化，不将模拟参数提供给网络
    if seed%2:
        step=np.sqrt(p)/r.uniform(4,25)
        x=np.round(x/step)*step
    x*=np.exp(r.normal(scale=0.004,size=(32,1)))
    a,s=features(x,250000.)
    return a,s,y

if __name__=="__main__":
    cfg={"train":(104000,128),"dev":(105000,32),"check":(106000,16)}
    for split,(seed,count) in cfg.items():
        data=[simulate(seed+i,(1024,2048,4096)[i%3],i%4,split=="check") for i in range(count)]
        a,s,y=[np.concatenate(arrs) for arrs in zip(*data)]
        np.savez(BASE/("辅助_"+split+".npz"),context=a,score=s,y=y,kind=np.repeat(np.arange(count)%4,32))
        print(split,a.shape,int(y.sum()),flush=True)


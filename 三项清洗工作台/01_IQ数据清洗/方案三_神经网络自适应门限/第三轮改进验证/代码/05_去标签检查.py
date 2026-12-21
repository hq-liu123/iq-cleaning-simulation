from refine import *
from scipy.io import savemat
import tempfile
orig,net=load_v2()
res=[]
d=OUT/'新批盲测/批次1'
inputs=readj(d/'日志/输入清单.json')
for m in inputs[::8]:
    f=d/m['src']
    with tempfile.TemporaryDirectory(dir=OUT/'tmp') as folder:
        p=Path(folder)/'anonymous.mat'
        x,fs=source_iq(f)
        savemat(p,dict(iq=x.reshape(-1,1),fs=fs,blockSamples=x.shape[1]))
        b,rt=source_iq(p)
        v,t0,t,good=scoreblocks(orig,net,b,rt)
        old=readcsv(d/'清洗结果'/m['id']/'判决.csv')
        assert good and len(old)==len(x)
        assert np.array_equal(v,np.array([float(z['循环谱对数得分']) for z in old]))
        assert np.array_equal(t,np.array([float(z['动态门限']) for z in old]))
        assert np.array_equal(v>t,np.array([z['判决']=='保留' for z in old]))
        res.append(dict(批次='盲测 1',编号=m['id'],去除字段='标签、信噪比、其他元数据及原文件名',得分一致=len(x),门限一致=len(x),判决一致=len(x)))
assert len(res)==5
table(OUT/'对照/去标签复核.csv',res)
print('无标签预测一致',sum(r['判决一致'] for r in res))

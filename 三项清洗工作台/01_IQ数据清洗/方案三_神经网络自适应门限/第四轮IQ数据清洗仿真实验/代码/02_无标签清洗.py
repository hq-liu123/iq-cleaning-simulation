"""只给 V2.0 看匿名 IQ、采样率及块长。对照用的 V1.0 决策来自同一轮前向计算。"""
from 配置 import ROOT,BASE,V2,LOG,batch,freeze,j,dump,sheet,digest
import sys,platform,time,importlib.util,tempfile,hashlib
from pathlib import Path
import refine
from refine import np,load_v2,source_iq
from scipy.io import savemat,whosmat
import scipy,torch
spec=importlib.util.spec_from_file_location('locked_v2',V2/'代码/03_预测.py')
v2=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)
settings=freeze()
bundle,net=load_v2()
assert bundle['epoch']==61
dump(LOG/'清洗环境.json',dict(Python=sys.version.split()[0],OS=platform.platform(),PyTorch=torch.__version__,NumPy=np.__version__,SciPy=scipy.__version__,基础模型轮次=bundle['epoch'],设备='CPU',输入变量=['iq','fs','blockSamples']))
assert not (LOG/'预测完成.json').exists(),'当前实验已经锁定判决，请用另一输出目录复跑'
tmp=ROOT/'tmp'
tmp.mkdir(exist_ok=True)
pred=[]
inventory=[]
start=time.monotonic()
for k in (1,2,3):
    srcbase=batch(k)
    files=j(srcbase/'日志/输入清单.json')
    assert len(files)==40
    for entry in files:
        key='B'+str(k)+'_'+entry['id']
        f=srcbase/entry['src']
        assert digest(f)==entry['hash']
        x,fs=source_iq(f)
        n=x.shape[1]
        assert len(x)==25
        target=ROOT/'清洗结果'/key
        with tempfile.TemporaryDirectory(dir=tmp) as tmpdir:
            # 生成器原始文件不动，只对匿名文件调用既有推理入口。
            anon=Path(tmpdir)/'input.mat'
            savemat(anon,dict(iq=x.reshape(-1,1),fs=fs,blockSamples=n))
            fields=[z[0] for z in whosmat(anon)]
            assert set(fields)=={'iq','fs','blockSamples'}
            rec=v2.run(bundle,net,anon,target,key)
            assert len(rec)==25 and all(r['增强启用']==1 for r in rec)
            assert all(r['IQ摘要']==refine.sha(b) for r,b in zip(rec,x))
            pred+=rec
            meta=j(target/'摘要.json')
            meta.update(来源=f.relative_to(ROOT).as_posix(),匿名输入字段=fields,模型='方案三 V2.0')
            dump(target/'摘要.json',meta)
        inventory.append(dict(编号=key,批次=k,输入=f.relative_to(ROOT).as_posix(),输入SHA256=entry['hash'],采样率Hz=fs,块长=n,块数=len(x),V2启用=True))
        del x
        if len(pred)%250==0:print('判决进度',len(pred),'/3000，耗时',round(time.monotonic()-start,1),'s',flush=True)
assert len(pred)==3000 and len(inventory)==120 and len(set(x['IQ摘要'] for x in pred))==3000
path=LOG/'核验前判决.csv'
sheet(path,pred);sheet(LOG/'匿名输入核对.csv',inventory)
assert freeze()==settings
dump(LOG/'预测完成.json',dict(匿名文件数=len(inventory),总块数=len(pred),增强启用=sum(r['增强启用'] for r in pred),保留数=sum(r['判决']=='保留' for r in pred),判决SHA256=digest(path),设计SHA256=digest(LOG/'实验设计.json'),输入索引SHA256=digest(LOG/'匿名输入核对.csv'),耗时秒=round(time.monotonic()-start,2)))
print('预测完成。已锁定 3000 条判决。')

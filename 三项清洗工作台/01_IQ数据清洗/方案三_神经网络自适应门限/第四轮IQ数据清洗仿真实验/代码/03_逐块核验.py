"""四轮仿真的事后计分。检查匿名判决、回读保留块、核对全部历史摘要。"""
from 配置 import *
import numpy as np
from scipy.io import loadmat
from collections import Counter
proof=j(LOG/'预测完成.json')
assert digest(LOG/'核验前判决.csv')==proof['判决SHA256']
assert digest(LOG/'实验设计.json')==proof['设计SHA256'] and digest(LOG/'匿名输入核对.csv')==proof['输入索引SHA256']
design=freeze()
assert proof['增强启用']==proof['总块数']==3000 and proof['匿名文件数']==120
anonymous={(r['编号'],int(r['块号'])):r for r in rows(LOG/'核验前判决.csv')}
assert len(anonymous)==3000
history={r['IQ摘要'] for r in rows(V2/'对照/逐块对照.csv')}
for path in (BASE/'特征缓存').glob('*.npz'):
    with np.load(path) as a:history.update(a['hashes'].tolist())
assert len(history)==16800
def ratio(a,b):return a/b if b else None
def stats(rs,version='V2.0'):
    tp,tn,fp,fn=[sum(a['标签']==v and a[version]==p for a in rs) for v,p in [(1,1),(0,0),(0,1),(1,0)]]
    n=len(rs)
    assert tp+tn+fp+fn==n
    return dict(版本=version,块数=n,含信号=tp+fn,纯噪声=tn+fp,保留=tp+fp,剔除=tn+fn,正确保留=tp,正确剔除=tn,误删=fn,误留=fp,准确率=(tp+tn)/n,信号保留率=ratio(tp,tp+fn),噪声剔除率=ratio(tn,tn+fp),保留集信号占比=ratio(tp,tp+fp),信号误删率=ratio(fn,tp+fn),噪声误留率=ratio(fp,fp+tn),F1=ratio(2*tp,2*tp+fp+fn))
def split(rr,k,vals,version='V2.0'):
    return [dict({k:v},**stats([a for a in rr if a[k]==v],version)) for v in vals]
out=[];files=[];plots=[];seen=set();verified=0;seedset=set()
for k in (1,2,3):
    d=batch(k)
    actual={v['fileName']:v for run in j(d/'日志/生成记录.json') for v in run['response']['files']}
    assert len(actual)==40
    for m in j(d/'日志/输入清单.json'):
        key='B'+str(k)+'_'+m['id']
        name=NAMES[m['code']]
        f=d/m['src']
        assert digest(f)==m['hash']
        seedset.add(m['seed'])
        mat=loadmat(f,variable_names=['labels','iq','fs','blockSamples','snrDb'])
        lab=mat['labels'].ravel();n=int(mat['blockSamples'].item());fs=int(mat['fs'].item())
        assert len(lab)==25 and set(lab)=={0,1} and mat['snrDb'].item()==m['db'] and lab.sum()==actual[f.name]['signalBlocks']
        iq=mat['iq'].reshape(25,n)
        assert np.isfinite(iq).all()
        target=ROOT/'清洗结果'/key
        checks=[];display=[]
        for i,b in enumerate(iq,1):
            rec=anonymous[key,i];truth=int(lab[i-1])
            h=hashlib.sha256(np.ascontiguousarray(b).tobytes()).hexdigest()
            assert h==rec['IQ摘要'] and h not in seen and h not in history
            seen.add(h)
            a=int(rec['原判决']);v=int(rec['判决']=='保留')
            s,t0,t=[float(rec[z]) for z in ('循环谱对数得分','原门限','动态门限')]
            assert v==int(s>t) and a==int(s>t0) and rec['增强启用']=='1'
            assert (int(rec['起点']),int(rec['终点不含']))==((i-1)*n,i*n)
            verdict=[['正确剔除','误留噪声'],['误删信号','正确保留']][truth][v]
            change=('改正' if v==truth else '新增错误') if a!=v else ('两版均正确' if v==truth else '两版均错')
            dest=''
            if v:
                path=target/rec['输出文件']
                dest=path.relative_to(ROOT).as_posix()
                saved=loadmat(path)
                assert saved['iq'].dtype==b.dtype and saved['iq'].ravel().tobytes()==b.tobytes()
                assert [int(saved[z].item()) for z in ['start','stop','block','blockSamples','fs']]==[(i-1)*n,i*n,i,n,fs]
                verified+=1
            else:assert not rec['输出文件']
            r=dict(批次=k,编号=key,类别=name,信噪比dB=m['db'],主种子=m['seed'],块号=i,标签=truth,核验=verdict,判决=rec['判决'],变化=change,
                得分=s,V1门限=t0,V2门限=t,起点=(i-1)*n,终点不含=i*n,采样率Hz=fs,块长=n,起始毫秒=(i-1)*n*1000/fs,结束毫秒=i*n*1000/fs,输入=f.relative_to(ROOT).as_posix(),输出=dest,IQ摘要=h)
            r.update({'V1.0':a,'V2.0':v})
            checks.append(r)
            amp=np.maximum.reduceat(np.abs(b),np.arange(96)*n//96)
            display.append(dict(i=i,y=truth,p=v,old=a,s=s,t0=t0,t=t,v=verdict,dest=dest,amp=np.round(amp,5).tolist()))
        st=stats(checks)
        assert st['保留']==len(list((target/'保留块').glob('*.mat')))
        files.append(dict(批次=k,编号=key,类别=name,信噪比dB=m['db'],主种子=m['seed'],采样率Hz=fs,块长=n,时长ms=n*1000/fs,输入=f.relative_to(ROOT).as_posix(),输出目录=target.relative_to(ROOT).as_posix()+'/保留块',**st))
        out+=checks
        plots.append(dict(id=key,name=name,rep=m['rep'],db=m['db'],fs=fs,n=n,src=f.relative_to(ROOT).as_posix(),rows=display))
    print('已核验',len(out),'块，输出回读',verified,flush=True)
assert set(design['主种子'])==seedset and len(seen)==3000 and len(files)==120
assert verified==proof['保留数']==len(list((ROOT/'清洗结果').rglob('*.mat')))
assert len(list((ROOT/'输入数据').rglob('*.mat')))==120
tot=stats(out);orig=stats(out,'V1.0')
assert tot['保留']==verified
snr=split(out,'信噪比dB',SNR)
batchstats=split(out,'批次',[1,2,3])
types=split(out,'类别',NAMES.values())
cross=[dict(类别=name,信噪比dB=db,**stats([r for r in out if r['类别']==name and r['信噪比dB']==db])) for name in NAMES.values() for db in SNR]
assert all(v['块数']==150 for v in cross) and all(v['块数']==1000 for v in batchstats)
seedstats=split(out,'主种子',sorted(seedset))
assert all(x['块数']==100 for x in seedstats)
for code,data in [('总体对照',[orig,tot]),('分批次',batchstats),('分信噪比',snr),('分类别',types),('类别与信噪比',cross),('逐文件',files),('逐块核验',out),('V1分信噪比',split(out,'信噪比dB',SNR,'V1.0')),('分主种子',seedstats)]:
    sheet(DIR/f'{code}.csv',data)
for title,fn in [('误判明细',lambda x:x['核验'].startswith('误')),('保留块索引',lambda x:x['V2.0']),('判决变化',lambda x:x['V1.0']!=x['V2.0'])]:
    sheet(DIR/f'{title}.csv',[a for a in out if fn(a)],out[0].keys())
result=dict(总体=tot,基线=orig,批次=batchstats,信噪比=snr,类别=types,交叉=cross,变化=dict(Counter(r['变化'] for r in out)),
    校验=dict(历史块=len(history),新数据唯一块=len(seen),与历史重复=len(history&seen),回读通过=verified,采样点合计=sum(r['块长'] for r in out),保留点数=sum(r['块长'] for r in out if r['V2.0']),文件数=len(files),有误判文件数=sum(x['准确率']<1 for x in files),最低文件准确率=min(x['准确率'] for x in files)),
    整体达标=tot['准确率']>.97)
dump(DIR/'核验汇总.json',result)
(DIR/'绘图数据.json').write_text(json.dumps(plots,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print('V2.0',tot);print('V1.0',orig);print('变化',result['变化'])

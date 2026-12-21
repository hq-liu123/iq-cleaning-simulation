"""独立核验两个版本的盲测结果。不训练、不改写判决，不排除任何块。"""
from refine import *
import os
def safe_table(p,rows,schema):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(schema))
        w.writeheader();w.writerows(rows)
def metrics(rr,m,label):
    tp,fn,tn,fp=[sum(a[m]==k and a['真值']==v for a in rr) for k,v in [(1,1),(0,1),(0,0),(1,0)]]
    assert len(rr)==tp+fn+tn+fp and len(rr)>0
    return dict(分组=label,方法=m,总块=len(rr),正确保留=tp,正确剔除=tn,误删=fn,误留=fp,保留=tp+fp,剔除=tn+fn,
        准确率=(tp+tn)/len(rr),信号保留率=tp/(tp+fn),噪声剔除率=tn/(tn+fp),输出信号占比=tp/(tp+fp) if tp+fp else None)
def paired(rr,label):
    return [metrics(rr,m,label) for m in ['原版','增强版']]
def total_by(rr,k):return [v for name in dict.fromkeys(x[k] for x in rr) for v in paired([x for x in rr if x[k]==name],str(name))]
def triplet(a):return ('改正' if a['增强版']==a['真值'] else '新增错误') if a['增强版']!=a['原版'] else ('仍错' if a['增强版']!=a['真值'] else '均正确')
def ratio(rr):return {v:sum(x['变化']==v for x in rr) for v in ['改正','新增错误','仍错','均正确']}
def jrelative(f):return os.path.relpath(f,OUT).replace('\\','/')
past=BASE/'第三轮仿真实验'
spec=readj(MD/'冻结记录.json')
assert all((d/'日志/预测完成.json').exists() for d in [OUT/'原批复测']+[OUT/f'新批盲测/批次{i}' for i in (1,2,3)])
known=set()
for f in (BASE/'特征缓存').glob('*.npz'):
    with np.load(f) as a:known.update(a['hashes'].tolist())
assert len(known)==12800
oldseeds={int(a['主种子']) for a in readcsv(BASE/'输入划分.csv')}
seen=set();records=[];displays=[];checks=[];byfile=[]
for idx in range(4):
    out=OUT/('原批复测' if not idx else f'新批盲测/批次{idx}')
    data=out if idx else past
    name=f'盲测 {idx}' if idx else '原批复测'
    log=out/'日志'
    pred=log/'读标签前判决.csv'
    lock=readj(log/'预测完成.json')
    assert lock['预测摘要']==digest(pred) and lock['基础权重']==spec['基础权重'] and lock['增强权重']==spec['增强权重']
    assert lock['输入清单摘要']==digest(data/'日志/输入清单.json')
    rows=readcsv(pred)
    assert len(rows)==1000
    source={(a['编号'],int(a['块号'])):a for a in rows}
    original={(a['编号'],int(a['块号'])):a for a in readcsv(past/'日志/读标签前判决.csv')} if not idx else {}
    inputs=readj(data/'日志/输入清单.json')
    cfg=readj(data/'日志/实验配置.json')
    assert cfg['生成器SHA256']==digest(BASE/'JavaDaima_new/Link/target/link-0.0.1-SNAPSHOT.jar')
    seeds={i['seed'] for i in inputs}
    assert len(seeds)==10 and not (seeds & oldseeds)
    oldseeds.update(seeds)
    rr=[]
    for m in inputs:
        key=m['id'];src=data/m['src'];dest=out/'清洗结果'/key
        assert digest(src)==m['hash']
        mat=loadmat(src,variable_names=['labels','iq','snrDb','fs','blockSamples'])
        y=mat['labels'].ravel();n=int(mat['blockSamples'].item());fs=int(mat['fs'].item())
        assert len(y)==25 and set(y)=={0,1} and mat['snrDb'].item()==m['db']
        waveform=mat['iq'].reshape(25,n)
        points=[];subset=[]
        for i,b in enumerate(waveform,1):
            a=source[key,i]
            h=sha(b)
            assert a['IQ摘要']==h and h not in known and h not in seen
            seen.add(h)
            if not idx:
                prev=original[key,i]
                assert (prev['判决']=='保留')==bool(int(a['原判决'])) and h==prev['IQ摘要']
            s=float(a['循环谱对数得分']);t=float(a['动态门限']);t0=float(a['原门限'])
            orig=int(a['原判决']);p=int(a['判决']=='保留');label=int(y[i-1])
            assert p==int(s>t) and orig==int(s>t0) and int(a['增强启用'])==1
            outfile=''
            if p:
                path=dest/a['输出文件']
                block=loadmat(path)
                assert block['iq'].ravel().tobytes()==b.tobytes() and block['iq'].dtype==b.dtype
                assert [int(block[k].item()) for k in ('start','stop','block','fs','blockSamples')]==[(i-1)*n,i*n,i,fs,n]
                outfile=jrelative(path)
            else:assert not a['输出文件']
            status=[['正确剔除','误留噪声'],['误删信号','正确保留']][label][p]
            d=dict(批次=name,编号=key,块号=i,真值=label,原版=orig,增强版=p,核验=status,得分=s,原门限=t0,增强门限=t,
                信噪比dB=m['db'],主种子=m['seed'],数据组=m['code'],采样率=fs,每块点数=n,起点=(i-1)*n,终点不含=i*n,
                输入=jrelative(src),输出=outfile,IQ摘要=h)
            d['变化']=triplet(d)
            subset.append(d)
            amp=np.maximum.reduceat(np.abs(b),np.arange(96)*n//96)
            points.append(dict(i=i,y=label,p=p,old=orig,t0=t0,s=s,t=t,v=status,amp=np.round(amp,5).tolist(),dest=outfile))
        assert len(list((dest/'保留块').glob('*.mat')))==sum(d['增强版'] for d in subset)
        byfile.extend([dict(批次=name,数据组=m['code'],信噪比=m['db'],**g) for g in paired(subset,key)])
        displays.append(dict(id=name+' · '+key,name=m['code'],db=m['db'],rep=m['rep'],fs=fs,n=n,src=jrelative(src),rows=points))
        rr+=subset
    assert len(rr)==1000 and all(sum(x['信噪比dB']==db for x in rr)==250 for db in (-16,-8,0,8))
    assert all(sum(x['数据组']==g and x['信噪比dB']==db for x in rr)==50 for g in ('link4a','link11','link16','link22','starlink') for db in (-16,-8,0,8))
    checks.append(dict(批次=name,判决文件摘要=digest(pred),文件数=len(inputs),块数=len(rr),输出回读=sum(d['增强版'] for d in rr),**ratio(rr)))
    records+=rr
    print(name,[(d['方法'],d['准确率'],d['误删'],d['误留']) for d in paired(rr,name)],flush=True)
ref=records[:1000];blind=records[1000:]
sheets={'整体对照':total_by(records,'批次')+paired(blind,'盲测合计'),'盲测信噪比':total_by(blind,'信噪比dB'),'复测信噪比':total_by(ref,'信噪比dB'),
        '分文件':byfile,'盲测各组':total_by(blind,'数据组'),'盲测分批分档':[dict(批次=label,**v) for label in ['盲测 1','盲测 2','盲测 3'] for v in total_by([r for r in blind if r['批次']==label],'信噪比dB')]}
for title,arr in sheets.items(): table(OUT/f'对照/{title}.csv',arr)
for title,test in [('逐块对照',lambda d:True),('误判明细',lambda d:d['真值']!=d['增强版']),('判决变化',lambda d:d['增强版']!=d['原版']),('保留块索引',lambda d:d['增强版']==1)]:
    safe_table(OUT/f'对照/{title}.csv',[x for x in records if test(x)],records[0])
assert len(seen)==4000 and len(known&seen)==0 and len(oldseeds)==140
save_json(OUT/'对照/核验汇总.json',dict(批次=checks,历史块=len(known),本轮唯一块=len(seen),重叠=0,盲测变化=ratio(blind),**{k:v for k,v in sheets.items() if k!='分文件'}))
(OUT/'对照/绘图数据.json').write_text(json.dumps(displays,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print('新批合计',sheets['整体对照'][-1])
print('盲测变化',ratio(blind))

"""独立核对预测行、样本顺序、输出分母和项目复测统计，生成便于查阅的错误记录。"""
from 基础 import *
from collections import Counter
import numpy as np
def check_text():
    assert all(sha(HOME/k)==v for k,v in load(LOG/'冻结文本规则.json').items())
    tally={k:Counter() for k in ['V2','V3']}
    missing=Counter();wrong=[];seen=set();n=0
    src=read(LOG/'文本核对.csv')
    for a in src:
        if a['集合']!='封存10万':continue
        f=a['文件'];i=int(a['编号'])
        orig=DATA/'封存输入'/f;gold=DATA/'封存答案'/f
        assert sha(orig)==a['输入摘要'] and sha(gold)==a['答案摘要']
        preds=[RES/f'文本逐条/{k}/{i:03}.jsonl' for k in ['V2','V3']]
        for k,p in zip(tally,preds):assert sha(p)==a[k]
        for r,y,old,new in zip(lines(orig),lines(gold),lines(preds[0]),lines(preds[1]),strict=True):
            assert json.loads(old['原文'])==r==json.loads(new['原文'])
            item=y['答案'];assert item['IQ文件'] not in seen;seen.add(item['IQ文件'])
            n+=1
            for k,pred in [('V2',old),('V3',new)]:
                assert pred['位置']==y['位置']
                gt=set(item.items());out=set(pred['字段'].items())
                tally[k].update(dict(正确=int(gt==out),重叠=len(gt&out),标准=len(gt),预测=len(out)))
            rec=new['字段']
            if rec!=item:
                keys=[k for k,v in item.items() if rec.get(k)!=v];extra=rec.keys()-item.keys()
                missing.update(['漏或错 '+q for q in keys]+['多 '+q for q in extra])
                wrong.append(dict(场景=a['场景'],文件=f,位置=y['位置'],原文=js(r),答案=js(item),提取=js(rec),缺项或错值='、'.join(keys),多提='、'.join(sorted(extra))))
    assert n==100000
    for row in load(RES/'文本汇总.json'):
        if row['集合']=='封存10万':
            c=tally[row['版本']]
            assert row['整条正确']==c['正确'] and rate(2*c['重叠'],c['预测']+c['标准'])==row['字段F1']
    sheet(RES/'文本封存错误.csv',wrong)
    print(tally,missing)
    return dict(总条数=n,独立文件名=len(seen),整条错误数=len(wrong),核对=tally,差异字段=missing)
def check_iq():
    policy=load(LOG/'冻结去重.json')
    for k,v in policy['代码'].items():assert sha(CODE/k)==v
    c=Counter()
    for n in (1,2,3):
        d=DATA/f'IQ批次{n}'
        refs=read(d/'参考.csv');pred=read(RES/f'IQ批次{n}判决.csv')
        rates=np.load(d/'采样率.npy');arr=np.load(d/'IQ.npy',mmap_mode='r')
        groups=Counter();uniq=set()
        for i,(r,q) in enumerate(zip(refs,pred,strict=True)):
            root=int(r['应保留行']);hit=int(q['增强保留行'])
            assert i==int(q['行'])==int(r['行']) and root<=i and hit<=i
            assert r['配对号']==refs[root]['配对号']
            groups[r['配对号']]+=1
            if root==i:uniq.add(root)
            else:assert root in uniq and rates[i]==rates[root]
            if hit!=i:
                assert rates[i]==rates[hit] and int(pred[hit]['增强保留行'])==hit
                if not q['相关值']:assert np.array_equal(arr[i],arr[hit])
                else:
                    a,b=arr[hit].astype(complex),arr[i].astype(complex);lag=int(q['偏移'])
                    if lag>0:a,b=a[:-lag],b[lag:]
                    if lag<0:a,b=a[-lag:],b[:lag]
                    rho=abs(np.vdot(a,b))/(np.linalg.norm(a)*np.linalg.norm(b))
                    assert abs(float(q['相关值'])-rho)<1e-7
            c.update(dict(总块数=1,正确去重=int(hit==root!=i),正确保留=int(root==hit==i),误删=int(root==i!=hit),漏删=int(root!=i==hit),错配=int(hit!=i and hit!=root)))
        assert len(uniq)==12000 and set(groups.values())=={2}
    tab=next(a for a in load(RES/'IQ汇总.json') if a['分组']=='总体' and a['方法']=='增强')
    assert all(tab[k]==v for k,v in c.items() if k!='错配') and c['错配']==tab['误配到其他来源']
    print(c);return c
if __name__=='__main__':save(LOG/'独立核验.json',dict(文本=check_text(),去重=check_iq()))

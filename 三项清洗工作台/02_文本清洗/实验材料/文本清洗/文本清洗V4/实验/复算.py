"""从输出和参考字段的键值对集合重新计算结果。校验原文、编号、来源与提示。"""
from 对照验证 import *
def main():
    c={v:Counter() for v in ['V3','V4']}
    failures=[];freq=Counter();ids=set()
    for fid,group,case,path,root,gold,old in finalset():
        data=lines(gold);a=lines(old);b=lines(RES/'V4'/(fid+'.jsonl.gz'))
        if path.suffix=='.txt':
            src=path.read_text(encoding='utf8').strip().split('\n\n')
        elif path.suffix=='.jsonl':src=lines(path)
        else:
            with path.open(encoding='utf8') as f:
                src=list(csv.DictReader(f,delimiter='\t' if path.suffix=='.tsv' else ','))
        for origin,ref,t,u in zip(src,data,a,b,strict=True):
            if not isinstance(origin,str):assert json.loads(t['原文'])==origin
            assert t['原文']==u['原文']
            if isinstance(origin,str):assert origin==u['原文']
            for key in ['位置','来源']:assert ref[key]==t[key]==u[key]
            y=ref['答案'];assert y['IQ文件'] not in ids;ids.add(y['IQ文件'])
            for tag,x in [('V3',t),('V4',u)]:
                left=set(y.items());right=set(x['字段'].items())
                c[tag].update(dict(条数=1,整条正确=int(left==right),正确字段=len(left&right),目标字段=len(left),输出字段=len(right),有提示=int(bool(x['问题']))))
            if u['字段']!=y:
                diff=[k for k in sorted(y.keys()|u['字段'].keys()) if y.get(k)!=u['字段'].get(k)]
                freq.update(diff)
                failures.append(dict(场景=case,记录编号=y['IQ文件'],来源=path.name,位置=ref['位置'],原文=u['原文'],差异字段='、'.join(diff),标准答案=dump(y),实际提取=dump(u['字段']),提示=' / '.join(u['问题'])))
    assert len(ids)==50000
    for row in obj(RES/'最终测试汇总.json'):
        stats=c[row['版本']]
        assert all(stats[k]==row[k] for k in stats)
        assert ratio(stats['整条正确'],stats['条数'])==row['整条准确率']
        assert ratio(2*stats['正确字段'],stats['目标字段']+stats['输出字段'])==row['字段F1']
    assert len(failures)==50000-c['V4']['整条正确']
    sheet(RES/'逐条错误.csv',failures)
    out=dict(不同文件名=len(ids),错误总数=len(failures),差异字段=freq,未提示的错例=sum(not x['提示'] for x in failures),独立计数=c)
    print(out);save(LOG/'独立复算.json',out)
if __name__=='__main__':main()

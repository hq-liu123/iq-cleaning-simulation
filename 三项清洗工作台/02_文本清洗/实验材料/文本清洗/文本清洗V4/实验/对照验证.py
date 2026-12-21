"""对照 V3 与 V4。先将输出封存，再用相同的字段判分。历史组读取经过摘要校验的 V3 原输出。"""
import sys,os,csv,json,hashlib,time,gzip
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
PROJECT=ROOT.parents[1]
V3=PROJECT.parents[1]/'03_冗余数据清洗/实验材料'
INITIAL='--initial' in sys.argv
MID='--mid' in sys.argv
CORE=ROOT/'实验/初版' if INITIAL else ROOT/'实验/中版' if MID else ROOT
OUT=Path(os.environ.get('TEXT_TEST_OUT',ROOT if INITIAL else ROOT/'交付验证' if MID else ROOT/'最终验证')).resolve()
RES=OUT/'对照结果';LOG=OUT/'日志';TEST=OUT/'新测试'
for folder in (RES,LOG,TEST):folder.mkdir(exist_ok=True,parents=True)
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def lines(p):
    with (gzip.open(p,'rt',encoding='utf8') if p.suffix=='.gz' else p.open(encoding='utf-8-sig')) as f:
        for line in f:yield json.loads(line)
def dump(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def obj(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def sheet(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as fp:
        wr=csv.DictWriter(fp,fieldnames=list(rows[0]))
        wr.writeheader();wr.writerows(rows)
def versions():
    for filename,h in obj(V3/'运行记录/冻结文本规则.json').items():
        if '文本V3' in filename:assert sha(V3/filename)==h
    return {name:sha(CORE/name) for name in ['文本清洗.py','提取规则.py','口语.py','字段语境.py']}
def historical():
    old=ROOT.parent/'大规模仿真实验/本轮结果'
    new=ROOT.parent/'文本清洗V2/验证实验'
    base=V3/'数据'
    names={'新12万':'文本','另测5万':'另测','终测6万':'终测','封存10万':'封存'}
    for row in read(V3/'运行记录/文本核对.csv'):
        i=int(row['编号']);group=row['集合'];name=row['文件'];stem=Path(name).stem
        if group=='原10万':
            root=old/'01_输入文本';path,=root.glob('*/'+name)
            ref=old/'02_标准答案'/(stem+'.jsonl')
        elif group=='原6000':
            root=new/'新增输入';path=root/name;ref=new/'新增答案'/name
        else:
            root=base/(names[group]+'输入');path=root/name;ref=base/(names[group]+'答案')/(stem+'.jsonl')
        baseline=V3/f'结果/文本逐条/V3/{i:03}.jsonl'
        assert sha(path)==row['输入摘要'] and sha(ref)==row['答案摘要'] and sha(baseline)==row['V3']
        yield f'R{i:03}',group,row['场景'],path,root,ref,baseline
def unseen():
    info=obj(ROOT/'新测试/记录.json')
    assert info['代码']==obj(ROOT/'实验/初版/冻结版本.json')
    for row in info['测试']:
        fid=row['编号'];path=ROOT/'新测试/输入'/row['文件'];ref=ROOT/'新测试/参考'/(fid+'.jsonl')
        assert sha(path)==row['输入摘要'] and sha(ref)==row['参考摘要']
        yield fid,'新样本',row['场景'],path,path.parent,ref,RES/f'V3/{fid}.jsonl.gz'
def transfer():
    folder=ROOT/'交付验证/新测试'
    info=obj(folder/'分批清单.json')
    assert info['代码']==obj(ROOT/'实验/中版/交付版本.json')
    for row in info['测试']:
        fid=row['编号'];path=folder/'输入'/row['文件'];ref=folder/'参考'/(fid+'.jsonl')
        assert sha(path)==row['输入摘要'] and sha(ref)==row['参考摘要']
        yield fid,'交付测试',row['场景'],path,path.parent,ref,RES/f'V3/{fid}.jsonl.gz'
def finalset():
    info=obj(TEST/'最后测试清单.json')
    assert info['代码']==versions() and sha(ROOT/'实验/最后测试集.py')==info['生成脚本']
    for row in info['测试']:
        fid=row['编号'];path=TEST/'输入'/row['文件'];ref=TEST/'参考'/(fid+'.jsonl')
        assert sha(path)==row['输入摘要'] and sha(ref)==row['参考摘要']
        yield fid,'最终测试',row['场景'],path,path.parent,ref,RES/f'V3/{fid}.jsonl.gz'
def worker(job):
    version,infile,root,dest=job
    sys.path.insert(0,str(CORE if version=='V4' else V3/'代码/文本V3'))
    from 文本清洗 import collect
    rows=collect([infile],root)
    with gzip.open(dest,'wt',encoding='utf8',compresslevel=2) as out:
        for a in rows:
            out.write(dump({k:a[k] for k in ['来源','位置','原文','问题']}|{'字段':{k:v for k,v in a['字段'].items() if v is not None}})+'\n')
    return len(rows)
def ratio(a,b):return round(a/b,10) if b else None
def record(g,k,v,c):
    n=c['总'];t=c['匹配'];p=c['提取'];r=c['目标']
    return dict(集合=g,场景=k,版本=v,条数=n,整条正确=c['对'],整条准确率=ratio(c['对'],n),目标字段=r,输出字段=p,正确字段=t,精确率=ratio(t,p),召回率=ratio(t,r),字段F1=ratio(2*t,p+r),漏项=c['漏'],多提=c['多'],值错=c['错'],无提示错误=c['未报'],有提示=c['提醒'],改对=c['改对'],退步=c['退步'])
def score(jobs,mode):
    counts=defaultdict(Counter);hits=Counter();samples={};trace=[];num=0
    with (RES/(mode+'差异.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(['集合','场景','输入文件','位置','原文','标准答案','V3','V4','V4提示','结果'])
        for fid,g,k,src,root,ref,old in jobs:
            now=RES/f'V4/{fid}.jsonl.gz'
            trace.append(dict(输出编号=fid,集合=g,场景=k,输入=src.name,输入摘要=sha(src),参考摘要=sha(ref),V3=sha(old),V4=sha(now)))
            for x,y,z in zip(lines(ref),lines(old),lines(now),strict=True):
                assert x['来源']==y['来源']==z['来源'] and x['位置']==y['位置']==z['位置'] and y['原文']==z['原文'],(fid,x['位置'],z['位置'])
                num+=1
                truth=x['答案'];before=y['字段'];after=z['字段']
                for v,out in [('V3',y),('V4',z)]:
                    vals=out['字段']
                    hit=sum(vals[t]==truth[t] for t in truth.keys() & vals.keys())
                    row={'总':1,'对':int(truth==vals),'提取':len(vals),'目标':len(truth),'匹配':hit,
                         '漏':len(truth.keys()-vals.keys()),'多':len(vals.keys()-truth.keys()),'错':len(truth.keys()&vals.keys())-hit,
                         '未报':int(vals!=truth and not out['问题']),'提醒':int(bool(out['问题'])),
                         '改对':int(v=='V4' and truth!=before and truth==after),'退步':int(v=='V4' and truth==before and truth!=after)}
                    counts[g,k,v].update(row);counts[g,'合计',v].update(row)
                    if truth!=vals:
                        for field in vals.keys()|truth.keys():
                            reason='多提' if field not in truth else '漏提' if field not in vals else '值错' if vals[field]!=truth[field] else ''
                            if reason:hits[g,v,field,reason]+=1
                state='改对' if truth==after!=before else '退步' if truth==before!=after else '仍有差异' if truth!=after else '两版一致'
                if state!='两版一致':
                    wr.writerow([g,k,z['来源'],z['位置'],z['原文'],dump(truth),dump(before),dump(after),dump(z['问题']),state])
                samples.setdefault((g,k,state),dict(集合=g,场景=k,原文=z['原文'],答案=truth,V3=before,V4=after,提示=z['问题'],状态=state))
    full=[record(*keys,c) for keys,c in counts.items()]
    sheet(RES/(mode+'分组.csv'),full)
    sheet(LOG/(mode+'校验.csv'),trace)
    errs=[dict(集合=g,版本=v,字段=field,错误=reason,个数=n) for (g,v,field,reason),n in hits.most_common()]
    if errs:sheet(RES/(mode+'字段错误.csv'),errs)
    totals=[a for a in full if a['场景']=='合计']
    save(RES/(mode+'示例.json'),list(samples.values()))
    save(RES/(mode+'汇总.json'),totals)
    for a in totals: print(a['集合'],a['版本'],a['条数'],a['整条正确'],a['整条准确率'],a['字段F1'],a['退步'])
    assert num=={'历史':436000,'新样本':100000,'交付测试':50000,'最终测试':50000}[mode]
def run(mode):
    assert versions()==obj(ROOT/('日志/冻结版本.json' if INITIAL else '日志/交付版本.json' if MID else '日志/最终版本.json'))
    jobs=list({'历史':historical,'新样本':unseen,'交付测试':transfer,'最终测试':finalset}[mode]())
    for v in (['V4'] if mode=='历史' else ['V3','V4']):
        d=RES/v;d.mkdir(exist_ok=True)
        work=[(v,p,base,d/(fid+'.jsonl.gz')) for fid,g,k,p,base,ref,old in jobs]
        with ProcessPoolExecutor(max_workers=5) as pool:
            print(mode,v,sum(pool.map(worker,work)),flush=True)
    score(jobs,mode)
if __name__=='__main__':
    t=time.perf_counter()
    run(sys.argv[1])
    print('秒',round(time.perf_counter()-t,2))

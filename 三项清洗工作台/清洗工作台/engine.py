"""每个任务在独立进程中执行，复用三套已验证的算法。"""
from common import *
from collections import Counter,defaultdict
from functools import lru_cache
import sqlite3, traceback, hashlib, html
import numpy as np
from scipy.io import loadmat
from 精确去重 import Unique, writeblock
import 相似去重 as similar
import 文本清洗 as extract

def ratio(a,b):return round(int(a)/int(b),9) if b else None
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def env(x,n=28):
    y=np.abs(x)
    return np.round(np.maximum.reduceat(y,np.linspace(0,len(y)-1,min(n,len(y)),dtype=int)).astype(float),9).tolist()

def variables(p,keys):
    try:return loadmat(p,variable_names=keys)
    except (NotImplementedError, ValueError, OSError) as e:
        try:
            import h5py
            with h5py.File(p,'r') as f:
                d={}
                for key in keys:
                    if key in f and isinstance(f[key],h5py.Dataset):
                        v=f[key][()]
                        if v.dtype.fields and {'real','imag'}<=v.dtype.fields.keys():v=v['real']+1j*v['imag']
                        d[key]=np.asarray(v)
                return d
        except Exception:raise ValueError('MAT 不能读取，请检查文件格式或导出为传统 MAT。'+str(e)) from e
def load_blocks(p,c):
    d=variables(p,['iq','IQ','I','Q','fs','Fs','sample_rate_hz','fs_hz','frame_samples','blockSamples','start','stop','block'])
    def pick(keys,default):
        return next((d[k].item() for k in keys if k in d),default)
    if 'iq' in d or 'IQ' in d:x=np.asarray(d.get('iq',d.get('IQ'))).squeeze()
    elif 'I' in d and 'Q' in d:
        a,b=d['I'].squeeze(),d['Q'].squeeze()
        if a.shape!=b.shape or np.iscomplexobj(a) or np.iscomplexobj(b):raise ValueError('I、Q 须为等长实数向量')
        x=a+1j*b
    else:raise ValueError('缺少 iq、IQ 或 I 和 Q 字段')
    if x.ndim!=1 or x.size<2 or x.dtype.kind!='c' or not np.isfinite(x).all():raise ValueError('IQ 必须是有限的一维复数向量')
    f0=pick(['fs','Fs','fs_hz','sample_rate_hz'],None)
    n0=pick(['blockSamples','frame_samples'],None)
    fs=float(c['fs'] or f0 or 0)
    n=float(c['block'] or n0 or 0)
    if not np.isfinite(fs) or fs<=0:raise ValueError('缺少有效采样率，请在参数中补充 Hz')
    if not n.is_integer() or n<(1024 if c['iq'] else 2):raise ValueError('缺少块长或块太短，请填写原始块长。IQ 清洗至少 1024 点')
    n=int(n)
    if len(x)%n:raise ValueError(f'{len(x)} 点无法按 {n} 点整分，未截断尾部')
    off=pick(['start'],0);first=pick(['block'],1)
    if int(off)!=off or int(first)!=first or off<0 or pick(['stop'],off+len(x))!=off+len(x):
        raise ValueError('采样起止位置或块号无效')
    return x.reshape(-1,n),fs,int(off),int(first),n0 is not None and n0!=n

def truth(p,c,n,changed):
    if c['label']=='off':return [None]*n,'未启用标签核验'
    if changed:return [None]*n,'块长已改变，原标签不参与核验'
    names=['labels','frame_labels'] if c['label']=='auto' else [c['label']]
    d=variables(p,names)
    found=[np.ravel(d[k]) for k in names if k in d]
    if not found:return [None]*n,'无逐块标签'
    if len(found)>1 and not np.array_equal(*found):return [None]*n,'两组标签冲突，请指定标签字段'
    lab=found[0]
    if len(lab)!=n or lab.dtype.kind not in 'fbiu' or not np.isin(lab,[0,1] if c['invert'] else [0,1,2]).all():
        return [None]*n,'标签编码或长度不匹配，未计入准确率'
    return [int(v==0 if c['invert'] else v>0) for v in lab],'已核验'

class Run:
    def __init__(self,job):
        self.job=job
        self.c=read(job/'配置.json')
        self.root=Path(read(job/'任务.json')['path'])
        self.db=sqlite3.connect(job/'明细.db')
        self.db.execute('create table detail (kind text, state text, bad integer, doc text, data text)')
        self.report={};self.plots=[];self.warnings=[];self.files=[];self.kept=[];self.inventory={};self.textlinks=defaultdict(list)
        self.t0=time.monotonic()
        self.stages=[k for k in TITLES if self.c[k]]
        self.progress('正在检查输入',0)
    def progress(self,msg,percent):
        save(self.job/'进度.json',dict(message=msg,pct=round(percent,1)))
        print(now(),msg,flush=True)
    def step(self,k,j,n,msg):
        self.progress(msg,3+93*(self.stages.index(k)+j/max(1,n))/len(self.stages))
    def add(self,k,status,row,bad=False,doc=''):
        self.db.execute('insert into detail values(?,?,?,?,?)',(k,status,int(bad),doc,dumps(row)))
    def warn(self,msg):
        self.warnings.append(msg);print('提示',msg,flush=True)
    @lru_cache(maxsize=2)
    def blocks(self,p):
        if p in self.inventory and digest(p)!=self.inventory[p]['SHA256']:
            raise ValueError('任务过程中输入发生变化，请重新运行')
        return load_blocks(p,self.c)
    def record_input(self,p,kind):
        if p not in self.inventory:
            self.inventory[p]=dict(类型=kind,文件=p.name,来源=str(p),字节=p.stat().st_size,SHA256=digest(p))
    def iq(self):
        c=self.c
        self.step('iq',0,1,'加载方案三模型与循环谱程序')
        from refine import scoreblocks,load_v2,selectbank
        model,net=load_v2()
        base=self.root/'01_IQ清洗';base.mkdir()
        records=[];stats=Counter();summ=[]
        for i,p in enumerate(self.files):
            self.step('iq',i,len(self.files),f'IQ {i+1}/{len(self.files)} · {p.name}')
            try:
                self.record_input(p,'MAT')
                x,fs,off,first,changed=self.blocks(p)
                if c['model']=='enhanced' and not selectbank(net,x.shape[1],fs):raise ValueError('该采样率和块长不支持 V2.0，请改用自动模式')
                scores,t0,t,enh=scoreblocks(model,net,x,fs)
                if c['model']=='base':t=t0;enh=False
                limits=t.astype(float)+c['bias']
                if not np.isfinite(limits).all() or not np.isfinite(scores).all():raise ValueError('得分或门限异常')
            except Exception as e:
                if not c['skip']:raise ValueError(f'{p.name} · {e}') from e
                self.warn(f'跳过 {p} · {e}');continue
            mode='V2.0' if enh else 'V1.0'
            if not enh and c['model']=='auto':self.warn(p.name+' 未覆盖当前采样率与块长，使用 V1.0')
            if len(x)==1:self.warn(p.name+' 只有一个块，文件内相对特征受限')
            lab,note=truth(p,c,len(x),changed)
            if note not in ('已核验','无逐块标签','未启用标签核验'):self.warn(p.name+' · '+note)
            num=f'F{i+1:04d}'
            wave=[];count=Counter()
            for j,(b,s,lim,y) in enumerate(zip(x,scores,limits,lab,strict=True)):
                keep=bool(s>lim);idx=first+j;start=off+j*len(b)
                decision='保留' if keep else '剔除'
                case=('正确保留' if keep else '误删') if y==1 else ('误留' if keep else '正确剔除') if y==0 else '未核验'
                out=''
                if (keep and c['export']) or (not keep and c['removed']):
                    out=f'{decision}块/{num}/block_{idx:07d}.mat'
                    writeblock(base/out,b,fs,start,idx)
                if keep:self.kept.append((p,j,idx,start,fs))
                count[decision]+=1;count[case]+=1
                r=dict(文件编号=num,文件=p.name,块号=idx,判决=decision,核验=case,标签=y,得分=float(s),门限=float(lim),
                       余量=float(s-lim),模式=mode,采样率Hz=fs,块长=len(b),起点=start,终点不含=start+len(b),输出=out,来源=str(p))
                self.add('iq',decision,r,case in ('误删','误留'),num)
                records.append(r)
                wave.append([idx,int(keep),case,float(s),float(lim),env(b)])
            stats.update(count)
            summ.append(dict(编号=num,文件=p.name,块数=len(x),模式=mode,保留=count['保留'],剔除=count['剔除'],标签状态=note,
                             准确率=ratio(count['正确保留']+count['正确剔除'],len(x)-count['未核验']),来源=str(p)))
            self.plots.append(dict(id=num,name=p.name,model=mode,fs=fs,n=x.shape[1],start=off,data=wave))
        if not records:raise ValueError('本次没有可处理的 IQ 数据')
        denom=len(records)-stats['未核验']
        sheet(base/'逐块判决.csv',records)
        sheet(base/'逐文件汇总.csv',summ)
        sheet(base/'误判明细.csv',[x for x in records if x['核验'] in ('误删','误留')],list(records[0]))
        sheet(base/'保留块索引.csv',[x for x in records if x['判决']=='保留'],list(records[0]))
        self.report['iq']=dict(文件数=len(summ),总块数=len(records),保留=stats['保留'],剔除=stats['剔除'],已核验=denom,
                               准确率=ratio(stats['正确保留']+stats['正确剔除'],denom),
                               误删=stats['误删'] if denom else None,误留=stats['误留'] if denom else None,
                               信号保留率=ratio(stats['正确保留'],stats['正确保留']+stats['误删']),
                               噪声剔除率=ratio(stats['正确剔除'],stats['正确剔除']+stats['误留']),
                               增强版文件=sum(a['模式']=='V2.0' for a in summ))
        self.db.commit()
    def text(self):
        c=self.c;dest=self.root/'02_文本清洗';dest.mkdir()
        docs=inputs(c,'docs')
        bench=c['mode']=='text'
        if c['paste'].strip() and not bench:
            p=dest/'粘贴原文.txt';p.write_text(c['paste'],encoding='utf8');docs.append(p)
        if not docs:raise ValueError('请先选择说明文本')
        ignored=[v.strip() for v in c['ignore'].splitlines() if v.strip()]
        stats=Counter();clean=[];review=[];mismatches=[];headers=set();linked=[]
        source=defaultdict(list)
        for path in self.files:source[path.name.casefold()].append(path)
        manifest=read(TEST/'最后测试清单.json')['测试'] if bench else []
        for j,p in enumerate(docs):
            self.step('text',j,len(docs),f'提取 {j+1}/{len(docs)} · {p.name}')
            try:
                self.record_input(p,'文本')
                content=extract.read_text(p);ext=p.suffix.lower()
                if ignored:
                    if ext in ('.txt','.md','.log'):content='\n'.join('' if any(k in line for k in ignored) else line for line in content.splitlines())
                    else:self.warn(p.name+' 为结构化文件，不应用忽略整行规则')
                if ext in ('.txt','.md','.log') and c['split']!='auto':
                    items=[('全文',content)] if c['split']=='file' else [(f'行 {i}',v) for i,v in enumerate(content.splitlines(),1) if v.strip()]
                else:items=list(extract.records(content,ext))
                if not items and not bench:items=[('文件',('文件为空或没有可读记录',''))]
                block=[extract.extract(p.name,pos,obj) for pos,obj in items]
            except Exception as e:
                if not c['skip'] or bench:raise ValueError(p.name+' · '+str(e)) from e
                self.warn(f'跳过 {p} · {e}');continue
            if bench:
                spec=manifest[j];ref=TEST/'参考'/(p.stem+'.jsonl')
                if digest(p)!=spec['输入摘要'] or digest(ref)!=spec['参考摘要']:raise ValueError('文本测试集摘要异常')
                answers=[json.loads(v) for v in ref.read_text('utf8').splitlines() if v]
                if len(answers)!=len(block):raise ValueError('分段参数改变了参考条目数量，请恢复自动分段并清空忽略规则')
            for i,r in enumerate(block):
                stats['n']+=1
                fields={k:v for k,v in r['字段'].items() if v is not None and (not c['fields'] or k in c['fields'])}
                notes=r['问题'].copy()
                absent=[k for k in c['required'] if k not in fields]
                if absent:notes.append('缺少必填项：'+'、'.join(absent))
                if not fields:notes.append('未提取到所选字段')
                if notes:stats['warn']+=1
                if fields:stats['ok']+=1
                publish=bool(fields and not (c['cleanOnly'] and notes))
                state='需核对' if notes else '已提取'
                row=dict(记录号=stats['n'],来源=p.name if bench else str(p),位置=r['位置'],字段=fields,提示=' / '.join(notes),已导出='是' if publish else '否')
                if c['raw']:row.update(原文=r['原文'],依据={k:v for k,v in r['依据'].items() if k in fields})
                if bench:
                    a=answers[i]
                    if a['位置']!=r['位置'] or a['来源']!=p.name:raise ValueError('记录位置与参考答案不相符，请恢复自动分段')
                    expected={k:v for k,v in a['答案'].items() if not c['fields'] or k in c['fields']}
                    stats['match']+=sum(fields[k]==expected[k] for k in fields.keys()&expected.keys())
                    stats['actual']+=len(fields);stats['expect']+=len(expected)
                    row['参考']=expected
                    row['核验']='正确' if fields==expected else '不符'
                    if fields==expected:stats['right']+=1
                    else:mismatches.append(row)
                if publish:
                    clean.append(dict(记录号=stats['n'],来源=row['来源'],位置=r['位置'],**fields,提示=row['提示']))
                    headers.update(fields)
                if notes:review.append(row)
                fname=fields.get('IQ文件')
                if source and fname:
                    found=source.get(Path(str(fname)).name.casefold(),[])
                    row['关联MAT']=str(found[0]) if len(found)==1 else ('同名多份，未关联' if found else '未匹配')
                    if len(found)==1:self.textlinks[found[0]].append(stats['n'])
                    linked.append(dict(记录号=stats['n'],文本=row['来源'],位置=r['位置'],IQ文件=fname,关联MAT=row['关联MAT']))
                    stats['linked']+=int(len(found)==1)
                self.add('text',state,row,row.get('核验')=='不符')
            self.db.commit()
        if not stats['n']:raise ValueError('未读到有效文本文件')
        cols=[k for k in FIELDS if k in headers]+sorted(headers-set(FIELDS))
        sheet(dest/'关键信息.csv',clean,['记录号','来源','位置',*cols,'提示'])
        with (dest/'关键信息.jsonl').open('w',encoding='utf8') as out:
            for r in clean:out.write(dumps(r)+'\n')
        sheet(dest/'需核对.csv',review,['记录号','来源','位置','提示','字段']+(['原文'] if c['raw'] else []))
        if linked:sheet(dest/'文本与IQ关联.csv',linked)
        if bench:sheet(dest/'提取差异.csv',mismatches,['来源','位置','字段','参考','提示']+(['原文'] if c['raw'] else []))
        summary=dict(记录数=stats['n'],含有效字段=stats['ok'],实际导出=len(clean),需核对=stats['warn'],空记录=stats['n']-stats['ok'])
        if source:summary['关联MAT记录']=stats['linked']
        if bench:summary.update(整条正确=stats['right'],整条准确率=ratio(stats['right'],stats['n']),字段F1=ratio(2*stats['match'],stats['actual']+stats['expect']))
        self.report['text']=summary

    def dedup(self):
        c=self.c;dest=self.root/'03_冗余清洗';dest.mkdir()
        bench=c['mode']=='dup'
        similar.LIMITS.update(c['limits'])
        self.step('dup',0,1,'准备去重数据')
        groups=defaultdict(list);meta={}
        if bench:
            for spec in read(DU/'数据/IQ生成记录.json'):
                j=spec['批次']
                if c['batch'] and c['batch']!=j:continue
                root=DU/f'数据/IQ批次{j}'
                if any(digest(root/file)!=spec[key] for file,key in [('IQ.npy','输入'),('采样率.npy','采样率'),('参考.csv','真值')]):
                    raise ValueError('去重实验数据摘要不符')
                self.record_input(root/'IQ.npy','去重波形')
                self.record_input(root/'采样率.npy','采样率')
                meta[j]=root
                groups[j]=[(root/'IQ.npy',i,i+1,0,float(fs)) for i,fs in enumerate(np.load(root/'采样率.npy'))]
        else:
            if not c['iq']:
                for p in self.files:
                    try:
                        self.record_input(p,'MAT')
                        x,fs,off,first,_=self.blocks(p)
                    except Exception as e:
                        if not c['skip']:raise ValueError(f'{p.name} · {e}') from e
                        self.warn(f'跳过 {p} · {e}');continue
                    self.kept.extend((p,j,first+j,off+j*x.shape[1],fs) for j in range(len(x)))
                if not self.kept:raise ValueError('没有可去重的块')
            for v in self.kept:groups[v[0] if c['scope']=='file' else 'all'].append(v)
        totals=Counter()
        records=[];self.pairs=[]
        for gi,(key,group) in enumerate(groups.items()):
            self.step('dup',gi,len(groups),f'去重 {gi+1}/{len(groups)} · {len(group)} 块')
            if bench:arr=np.load(meta[key]/'IQ.npy',mmap_mode='r',allow_pickle=False)
            def fetch(i):
                p,j,*_=group[i]
                return arr[j] if bench else self.blocks(p)[0][j]
            if c['method']=='similar':base,selected,details=similar.detect([v[-1] for v in group],fetch)
            else:
                u=Unique()
                base=selected=[u.add(i,v[-1],fetch(i),lambda i=i:fetch(i))[0] for i,v in enumerate(group)]
                details={}
            if bench:gold=rows(meta[key]/'参考.csv')
            offset=len(records)
            for i,(p,j,b,start,fs) in enumerate(group):
                k=int(selected[i]);out=f'唯一IQ/U{offset+k+1:07}.mat' if c['export'] and not bench else ''
                if i==k and out:writeblock(dest/out,fetch(i),fs,start,b)
                corr,lag,fine=details.get(i,('','',''))
                why='保留' if i==k else '精确副本' if base[i]!=i else '相似副本'
                totals[why]+=1
                row=dict(编号=offset+i+1,文件=p.name if not bench else f'批次 {key}',块号=b,判定=why,最终编号=offset+k+1,
                         相关值=corr,偏移点数=lag,细节相关=fine,采样率Hz=fs,起点=start,输出=out,来源=str(p),
                         对应文件=group[k][0].name,对应块号=group[k][2],对应来源=str(group[k][0]))
                if self.c['text']:row['同文件文本记录号']=self.textlinks.get(p,[])
                if i!=k and len(self.pairs)<30:
                    self.pairs.append(dict(id=offset+i+1,to=offset+k+1,why=why,corr=corr,lag=lag,
                                           a=env(fetch(i),128),b=env(fetch(k),128)))
                if bench:
                    ref=int(gold[i]['应保留行'])
                    case='正确去重' if ref==k!=i else '正确保留' if ref==k==i else '误删' if ref==i else '漏删' if k==i else '误配'
                    totals[case]+=1
                    row.update(参考编号=offset+ref+1,核验=case,场景=gold[i]['组'])
                self.add('dup',why,row,row.get('核验') in ('误删','漏删','误配'))
                records.append(row)
            self.db.commit()
        keys=list(records[0]) if records else ['编号','文件','块号','判定','最终编号','输出']
        sheet(dest/'全量记录.csv',records,keys)
        sheet(dest/'唯一块清单.csv',[r for r in records if r['判定']=='保留'],keys)
        sheet(dest/'重复映射.csv',[r for r in records if r['判定']!='保留'],keys)
        n=len(records);keep=totals['保留']
        summary=dict(输入块数=n,唯一块=keep,重复块=n-keep,精确副本=totals['精确副本'],相似副本=totals['相似副本'],重复占比=ratio(n-keep,n))
        if bench:
            summary.update(判决准确率=ratio(n-totals['误删']-totals['漏删'],n),
                           重复检出率=ratio(n-keep-totals['误删'],n-keep-totals['误删']+totals['漏删']),
                           误删=totals['误删'],漏删=totals['漏删'],误配=totals['误配'])
        self.report['dup']=summary

    def finish(self):
        if 'text' in self.report and 'iq' in self.report and not self.c['dup']:
            rec=rows(self.root/'01_IQ清洗/保留块索引.csv')
            for r in rec:r['同文件文本记录号']=self.textlinks.get(Path(r['来源']),[])
            if rec:sheet(self.root/'01_IQ清洗/保留块与文本.csv',rec)
        self.db.execute('create index kind on detail(kind,state)')
        self.db.commit()
        self.db.close()
        sheet(self.root/'输入清单.csv',list(self.inventory.values()),['类型','文件','来源','字节','SHA256'])
        checksum=hashlib.sha256(dumps([(v['类型'],v['文件'],v['SHA256']) for v in self.inventory.values()]).encode()).hexdigest()
        res=dict(stats=self.report,signature=checksum,warnings=self.warnings,elapsed=round(time.monotonic()-self.t0,2),
                 name=self.c['name'],time=now(),mode=self.c['mode'])
        save(self.root/'统计汇总.json',res)
        save(self.job/'图表.json',dict(plots=self.plots,pairs=getattr(self,'pairs',[])))
        save(self.job/'结果.json',res)
        from studio_report import render
        render(self.root,res,self.c,self.plots)
        self.progress('已完成，结果保存在 '+str(self.root),100)
    def run(self):
        if (self.c['iq'] or self.c['dup']) and self.c['mode']!='dup':
            self.files=inputs(self.c,'mats')
            if not self.files:raise ValueError('请选择 MAT 文件')
        if self.c['iq']:self.iq()
        if self.c['text']:self.text()
        if self.c['dup']:self.dedup()
        self.finish()

if __name__=='__main__':
    job=Path(sys.argv[1])
    try:Run(job).run()
    except Exception as e:
        traceback.print_exc()
        save(job/'错误.json',dict(message=str(e) or type(e).__name__))
        sys.exit(1)

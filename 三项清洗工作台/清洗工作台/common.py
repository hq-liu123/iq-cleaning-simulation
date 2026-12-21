"""统一工作台的路径、参数与输入检查。"""
import csv, json, os, math, re, sys, time
from pathlib import Path
from datetime import datetime
APP = Path(__file__).resolve().parent
ROOT = APP.parent
STORE = APP/'运行结果'
STORE.mkdir(exist_ok=True)
IQ = ROOT/'01_IQ数据清洗/方案三_神经网络自适应门限'
FOUR = IQ/'第四轮IQ数据清洗仿真实验'
TEXT = ROOT/'02_文本清洗/实验材料/文本清洗/文本清洗V4'
TEST = TEXT/'最终验证/新测试'
DU = ROOT/'03_冗余数据清洗/实验材料'
LIB = ROOT/'01_IQ数据清洗/仿真实验/循环谱清洗仿真/.venv/Lib/site-packages'
sys.path[:0]=[str(LIB),str(TEXT),str(DU/'代码'),str(IQ/'第三轮改进验证/代码')]
EXT={'.txt','.md','.json','.csv','.tsv','.log','.jsonl'}
LIMITS={'候选分数':[.28,0,1,.01],'最多候选':[8,1,128,1],'最大错位点数':[16,1,128,1],
        '最低相关':[.985,.5,1,.001],'最低分段相关':[.945,.3,1,.001],
        '弱变化相关':[.65,0,1,.01],'局部残差占比':[.36,0,1,.01],'最少点数':[512,512,2000000,1]}
DEFAULT=dict(name='',iq=True,text=True,dup=True,mats=[],docs=[],paste='',recursive=True,
             mode='normal',model='auto',bias=0,fs='',block='',label='auto',invert=False,
             split='auto',fields=[],required=[],ignore='',raw=True,cleanOnly=False,
             method='similar',limits={k:v[0] for k,v in LIMITS.items()},scope='all',
             export=True,removed=False,skip=False,out='',batch=0)
FIELDS=['IQ文件','采样率Hz','块数','块长(点)','总点数','帧号','块号','片段','标注','预测标签','处置','波形','调制',
        '中心频率Hz','带宽Hz','峰值频率Hz','信噪比dB','设定信噪比dB','实测信噪比dB','时长ms','每块时长ms','信号状态','干扰情况','数据划分',
        '起点','终点(含)','终点(不含)','采集时间','采集地点','设备']
TITLES={'iq':'IQ 清洗','text':'文本提取','dup':'冗余清洗'}
def now():return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def dumps(obj):return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))
def read(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,obj):
    tmp=p.with_suffix('.part')
    tmp.write_text(dumps(obj),encoding='utf8')
    for i in range(10):
        try:tmp.replace(p);return
        except PermissionError:time.sleep(.04)
    tmp.replace(p)
def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def cell(v):
    if isinstance(v,(dict,list)):v=dumps(v)
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):v="'"+v
    return v
def sheet(p,data,keys=None):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); keys=keys or list(data[0])
        w.writerow(keys)
        for row in data:w.writerow([cell(row.get(k,'')) for k in keys])
def validate(c):
    if not isinstance(c,dict):raise ValueError('配置格式不正确')
    cfg={k:c.get(k,v) for k,v in DEFAULT.items()}
    for k,v in DEFAULT.items():
        if type(v) in (bool,list,str) and k not in ('fs','block') and not isinstance(cfg[k],type(v)):raise ValueError('参数格式有误 '+k)
        if isinstance(v,list) and not all(isinstance(x,str) for x in cfg[k]):raise ValueError('列表格式错误 '+k)
    for k,opts in dict(mode=['normal','iq','text','dup'],method=['exact','similar'],model=['auto','base','enhanced'],
                       split=['auto','line','file'],scope=['all','file'],label=['auto','labels','frame_labels','off'],batch=[0,1,2,3]).items():
        if cfg[k] not in opts:raise ValueError('参数超出范围 '+k)
    if cfg['mode']!='normal':
        for k in TITLES:cfg[k]=k==cfg['mode']
        if cfg['mode']=='dup':cfg['scope']='all'
    if not any(cfg[k] for k in TITLES):raise ValueError('请至少启用一个清洗模块')
    if cfg['mode']=='dup':
        for i in ([cfg['batch']] if cfg['batch'] else [1,2,3]):
            if not all((DU/f'数据/IQ批次{i}'/n).is_file() for n in ('IQ.npy','采样率.npy','参考.csv')):
                raise ValueError(f'请先下载并合并解压 dedup-b{i}.zip，再复测本批次。')
    if cfg['mode']=='normal':
        if (cfg['iq'] or cfg['dup']) and not cfg['mats']:raise ValueError('请选择 MAT 文件或目录')
        if cfg['text'] and not (cfg['docs'] or cfg['paste'].strip()):raise ValueError('请选择说明文件或粘贴一段文本')
    if len(cfg['paste'])>2000000:raise ValueError('粘贴文本过长，请改用文件')
    for k in ('required','fields'):
        if any(s not in FIELDS for s in cfg[k]):raise ValueError('不支持的字段')
    if cfg['fields'] and not set(cfg['required'])<=set(cfg['fields']):raise ValueError('必填字段必须在提取范围内')
    def num(x,a,b,integer=False,name=''):
        try:x=float(x)
        except (ValueError,TypeError):raise ValueError(name+' 请填写数字')
        if not a<=x<=b or (integer and not x.is_integer()):raise ValueError(f'{name} 请填写 {a} 至 {b} 范围内的'+('整数' if integer else '数值'))
        return int(x) if integer else x
    cfg['bias']=num(cfg['bias'],-1000000,1000000,name='门限偏移')
    if cfg['fs']!='':cfg['fs']=num(cfg['fs'],.000001,1e14,name='采样率')
    if cfg['block']!='':cfg['block']=num(cfg['block'],1024 if cfg['iq'] else 2,2**31,True,'块长')
    if not isinstance(cfg['limits'],dict):raise ValueError('去重参数格式错误')
    cfg['limits']={k:num(cfg['limits'].get(k,v[0]),v[1],v[2],v[3]==1,k) for k,v in LIMITS.items()}
    cfg['name']=cfg['name'].strip()[:60] or (' + '.join(v for k,v in TITLES.items() if cfg[k]))
    if cfg['out'].strip():
        p=Path(cfg['out'].strip().strip('"'))
        if not p.is_absolute() or not p.is_dir():raise ValueError('请指定已有的输出目录')
        cfg['out']=str(p.resolve())
    else:cfg['out']=''
    return cfg
def inputs(c,key):
    if c['mode']=='iq' and key=='mats':
        paths=[FOUR/r['输入'] for r in rows(FOUR/'统计/逐文件.csv') if not c['batch'] or int(r['批次'])==c['batch']]
        if any(not p.is_file() for p in paths):
            raise ValueError('第四轮数据尚未解压齐全。请下载对应批次的全部 iq-r4-b 系列 ZIP，合并解压到同一目录。')
        return paths
    if c['mode']=='text' and key=='docs':
        paths=sorted((TEST/'输入').glob('Z*.*'))
        if len(paths)!=10:raise ValueError('请解压 Windows 主包以取得文本复测数据。')
        return paths
    if c['mode']!='normal':return []
    allow={'.mat'} if key=='mats' else EXT
    dest=Path(c['out']) if c['out'] else STORE
    result={}
    for url in c[key]:
        if not url.strip():continue
        f=Path(url.strip().strip('"')).resolve()
        if not f.exists():raise ValueError('文件或文件夹不存在 '+str(f))
        if f.is_dir():
            if dest.is_relative_to(f) or f==ROOT or f==APP:raise ValueError('请选择更具体的输入目录，避免将输出作为输入。')
            files=sorted((f.rglob('*') if c['recursive'] else f.glob('*')),key=lambda x:str(x).lower())
        else:files=[f]
        group=[p.resolve() for p in files if p.is_file() and p.suffix.lower() in allow]
        if not group:raise ValueError('没有匹配的文件 '+str(f))
        result.update(dict.fromkeys(group))
    return list(result)
def demo():
    data=[row for row in rows(FOUR/'统计/逐文件.csv') if (FOUR/row['输入']).is_file()]
    paths=[str(FOUR/x['输入']) for x in data if x['编号'] in ('B1_F01','B2_F17')]
    return dict(mats=paths,docs=[str(TEXT/'验证/试用备注.txt')],tiny=str(DU/'检查/演示输入/小样本.mat'),
                paste='\n\n'.join(f'{Path(x["输入"]).name}，采样率 {x["采样率Hz"]} Hz，共 {x["块数"]} 块，每块 {x["块长"]} 点，设定信噪比 {x["信噪比dB"]} dB。' for x in data if x['编号'] in ('B1_F01','B2_F17')))

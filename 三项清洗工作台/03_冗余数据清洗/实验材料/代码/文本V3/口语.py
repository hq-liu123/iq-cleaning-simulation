"""只在有物理量上下文时转换中文数词，不改文件名、标签编码或设备编号。"""
import re
from decimal import Decimal

DIG={c:i for i,c in enumerate('零一二三四五六七八九')}
DIG.update({'〇':0,'两':2})
C='零〇一二两三四五六七八九'
U={'十':10,'百':100,'千':1000}
def segment(s):
    if not s: return 0
    if all(ch in DIG for ch in s): return int(''.join(str(DIG[c]) for c in s))
    total=0; prev=10000; d=None
    for ch in s:
        if ch in DIG:
            if d not in [None,0]: raise ValueError
            d=DIG[ch]
        else:
            unit=U[ch]
            if unit>=prev or d==0 or (d is None and (unit!=10 or total)): raise ValueError
            total+=(d or 1)*unit
            prev=unit; d=None
    if prev>=100 and d and '零' not in s and '〇' not in s: raise ValueError
    return total+(d or 0)
def cn(s):
    if '点' in s and s[-1] in '百千万亿':
        factor={'百':100,'千':1000,'万':10000,'亿':100000000}[s[-1]]
        return format(Decimal(cn(s[:-1]))*factor,'f')
    a,sep,f=s.partition('点')
    if sep and (not f or any(c not in DIG for c in f)):raise ValueError
    def count(a):
        for ch,mul in [('亿',10**8),('万',10**4)]:
            if ch in a:
                left,right=a.split(ch,1)
                if not left or ch in right or (right and len(right)==1):raise ValueError
                return segment(left)*mul+count(right)
        return segment(a)
    if not a:raise ValueError
    k=str(count(a))
    if sep:k+='.'+''.join(str(DIG[c]) for c in f)
    return k
_CH=rf'[{C}十百千万亿]+(?:点[{C}]+[百千万亿]?)?'
_PHYS=re.compile(rf'(?P<sign>负|正)?(?P<x>{_CH})(?=\s*(?:[个]?(?:数据点|复数点|样点|采样点|点(?![零〇一二两三四五六七八九])|次采样)|分贝|[kmg]?hz|[千兆吉]?赫兹?|dB|[毫微]?秒|[umμ]?s\b))',re.I)
def num(m):
    try:return ('-' if m['sign']=='负' else '')+cn(m['x'])
    except (KeyError,ValueError):return m[0]
_BETWEEN=re.compile(r'(?P<k>采样率|采样频率|中心频率|中心频点|时长|信噪比|带宽|fs|fc|snr)\s*(?:已|已经)?(?:从|由)\s*[-+.\d]+\s*(?:[a-zA-Zμ/]+|[千兆吉]?赫兹?|[毫微]?秒)?\s*(?:调整|改|更改|更正|修改|改设|变更|更新|修订|切换|调)(?:到|至|成|为)\s*(?=[-+.\d])',re.I)
_HILO=re.compile(r'信号(?:功率)?\s*比\s*(?:噪声|噪音)(?:功率)?\s*(高|低)(?:了|出)?\s*(\d+(?:\.\d+)?)\s*(?:dB|分贝)',re.I)
def change(m):
    return '信噪比 '+('-' if m[1]=='低' else '')+m[2]+' dB'
def expand(s):
    s=re.sub(r'一秒钟?(?=\s*(?:采|记|取|录|收|总计|一共))','每秒',s)
    s=s.replace('个分贝','分贝')
    s=_PHYS.sub(num,s)
    s=re.sub(r'(采样率|采样频率|中心频率|带宽|时长|信噪比)(?:采用|用的是|用|选用|设成|定为|取值为|设置成|选取)\s*(?=[+\-.\d])',r'\1 ',s)
    s=re.sub(r'(?i)(?<=\d)\s*(?:个)?(?:千|万)赫兹',lambda m:' kHz' if '千' in m[0] else '万次/秒',s)
    s=re.sub(r'(?<=\d)\s*分贝',' dB',s)
    s=re.sub(r'负(?=\d)','-',s)
    s=_HILO.sub(change,s)
    s=re.sub(r'噪声(?:功率)?\s*比\s*信号(?:功率)?\s*(高|低)(?:出|了)?\s*(\d+(?:\.\d+)?)\s*(?:dB|分贝)',lambda m:'信噪比 '+('-' if m[1]=='高' else '')+m[2]+' dB',s,flags=re.I)
    s=re.sub(r'(?<![\w.])([+-]?(?:\d+(?:\.\d+)?|\.\d+)\s*(?:[kmg]?Hz|[kmg]?Sa/s|[千兆吉]?赫兹?))\s*的?\s*(采样率|取样率|采样频率|带宽|中心频率)',r'\2 \1 ',s,flags=re.I)
    s=re.sub(r'以\s*(\d+(?:\.\d+)?\s*(?:[kmg]?Hz|[kmg]?Sa/s|[千兆吉]?赫兹?))\s*的?\s*(采样率|取样率|采样频率|带宽|中心频率)',r'\2 \1 ',s,flags=re.I)
    s=re.sub(r'采样节拍(?:为|是)?每秒\s*(\d+)\s*次',r'采样率 \1 Hz',s)
    s=re.sub(r'(?:这段|本段|这份)(?:音频|录波|记录|采样|信号)(?:约有|有|长|持续)\s*(?=[\d.]+\s*(?:毫秒|微秒|秒|ms|us))','时长 ',s)
    s=_BETWEEN.sub(lambda m:m['k']+'更正为 ',s)
    s=re.sub(r'(?<!\w)(?:当前|现在|实际|最终|目前)(?:使用的|的)?(采样率|采样频率|带宽|中心频率|时长|信噪比)\s*(?:已设为|是|为|=|:)?\s*(?=[+\-.\d])',r'\1更正为 ',s)
    s=re.sub(r'(?:每秒钟?|一秒钟?)\s*(?:可|能|总计|一共)?\s*(?:采集|采样|记录|获取|收到|收进|收集|收|读取|采|取)?(?:到|取|了)?\s*(\d+(?:\.\d+)?)\s*([百千万亿]?)\s*个?(?:数据点|复数点|采样点|样点|点|次采样)',r'每秒采\1\2点',s)
    s=re.sub(r'(?i)(?<![a-z])(?:sampling[_ ]frequency|sampling[_ ]freq|sample[_ ]rate|采样速度|采样频次|取样频率|取样率)(?![a-z])','采样率',s)
    s=re.sub(r'(?i)(?<![a-z])(?:centre[ _]frequency|center[ _]freq|调谐频率|中心载频)(?![a-z])','中心频率',s)
    s=re.sub(r'(?i)(?<=\d)\s*(k|m|g)?samples?/s\b',lambda m:' '+(m[1] or '')+'Sa/s',s)
    s=re.sub(r'(?:截了|录制了|录下来了|录了共|共录了|一共录了|录了约|截取时长|录音长度|录制长度|采集长度)(?=\s*[\d.]+\s*(?:ms|us|μs|s|[毫微]?秒))','时长 ',s)
    s=re.sub(r'(?:在|由|使用了?)\s*([A-Za-z][\w.-]*\d[A-Za-z0-9_.-]*)\s*(?:上|进行|完成)?(?:采集|录制|录的|录下|采的|接收)',r'设备 \1 ',s)
    return s

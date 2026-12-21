"""把有明确量纲的口语、数量和速率规范成旧解析器认识的表达。保留原文作为依据。"""
import re
from decimal import Decimal, InvalidOperation
from 口语 import cn

# 条件和否定语句仍由提取规则判断。对比确定信息和推测时只作用于相应分句。
HEDGE = re.compile(
    r"(?:(?:有些|有点儿?|有几分|多少有点|很|较|比较|更|酷|貌似|看上去|看起来|听上去|听起来|看着|听着|感觉|颇|挺|略|倒|蛮|太)像"
    r"|(?:像是?|类似于?)\s*(?:一段|一条|是)?(?:纯噪声|纯噪音|普通信号|高价值信号|目标信号|背景噪声)"
    r"|(?:尚|仍|还|暂)?(?:没|未|没有)(?:有)?(?:定论|定下|下结论|确认|核实|核定|确定|认定|定性)"
    r"|(?:暂时|暂且|初步|暂|先)(?:认为|定为|看作|列为|当作|当成|归入|视为|归为|判断|按|标为)"
    r"|大概率|貌似|疑似|疑为|不排除|据说|猜测|很可能|可能是|似乎|待定|推测|或许|也许|不确定|不好说|不好判断|说不清|尚需确认|存疑"
    r"|(?:probably|perhaps|maybe|possibly|uncertain|suspected|unconfirmed)\b)", re.I
)
# 对来源和预测的分隔仅在后面出现独立主语时生效，避免把“如果”条件切成事实。
# 先找说话主体，再看陈述动词。操作人员复核与设备分类放到不同字段。
MODEL = r"(?:机器学习模型|自动识别系统|预测模型|识别模型|软件系统|计算机|检测器|判别器|分类器|识别器|网络|模型|算法|机器|系统|电脑|软件|程序|识别端|AI)"
PERSON = r"(?:人工|标注人员|复核人员|审核员|标注员|操作员|值班员|实验员|老师|同学|人工复核|手工|真值|真实标签|原始标签)"
ACTION = r"(?:认为|推断|预测|判别|判定|判断|判读|判作|判成|判为|输出|识别|分类|归类|给出|给的|给|标注|标为|结论|检出|复核|确认为|确认|报告|评估|鉴定|区分|认定)"
# 动词或显式输出槽位必选，防止把“电脑背景噪声”当作模型预测。
SLOT = r"(?:标签|类别|结果|判决|判断|类型|分类|结论|识别|预测|输出|意见)"
ACTOR = re.compile(rf"(?P<m>{MODEL}|{PERSON})\s*(?:自动|初步|最终|复核后|运行后|直接|这边|这次|分析后)?\s*(?:的\s*)?(?:{ACTION}|{SLOT})",re.I)
def stated_role(prefix):
    actors=list(ACTOR.finditer(prefix))
    if not actors:return None
    m=actors[-1]
    if len(prefix)-m.end()>18:return None
    return '预测标签' if re.fullmatch(MODEL,m['m'],re.I) else '标注'

CLAIM = (r"(?:人工(?:核实|确认|标注|判定|复核)|真实标签|实际类别|确认是|实际是|预测标签|机器(?:判断|判定|识别|预测|分类|输出)|系统(?:判定|判为|判断|识别|预测|分类|输出)|模型(?:判|预|输出|给|识别|分类)|"
         r"算法(?:判|预|输出|给|识别|分类)|(?:采样|取样)(?:频率|率|每秒)|每秒|总帧数|帧数|块数|信噪比|实测信噪比|"
         r"中心频率|采集时长|设备编号|总时长|SNR\b|Fs\b|Fc\b|有些像|疑似|可能是|似乎|很像|看起来像)")
BOUNDARY=re.compile(r"(?:[|]+|(?:但(?:是)?|不过|然而|同时|而|并且|以及|且|却|另有|另外)\s*|\s+)(?="+CLAIM+"|"+MODEL+"|"+PERSON+r")",re.I)
def clauses(text):
    for item in re.split(r"[,。;!\n、]+",text):
        if not item.strip():continue
        if re.search(r"如果|假如|假设|若是|要求|请勿|计划|示例|举例|课堂|课件|教程|模板|请把|请将",item):
            yield item
        else:
            if HEDGE.search(item) or re.search(r'[|]|但|不过|然而|并且|以及|疑似',item):
                yield from BOUNDARY.split(item)
            else:
                yield item

_RAW=r"(?:[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?(?:\s*[百千万亿])?|[〇零一二两三四五六七八九十百千万亿]+(?:点[〇零一二三四五六七八九]+[百千万亿]?)?)"
_SIZE={'百':100,'千':1000,'万':10000,'亿':100000000}
def value(raw):
    raw="".join(raw.split())
    if len(raw)>36:raise ValueError
    if raw[0].isdigit():
        v=Decimal(raw[:-1])*_SIZE[raw[-1]] if raw[-1] in _SIZE else Decimal(raw)
    else:
        v=Decimal(cn(raw))
    if v<=0 or v>10**16:raise ValueError
    return v

def count_value(raw):
    m=re.fullmatch(rf'({_RAW})\s*(?:个|条)?(?:帧|段|块|frames?|blocks?)?',str(raw),re.I)
    if not m:raise ValueError
    v=value(m[1])
    if int(v)!=v:raise ValueError
    return int(v)

COUNT_KEYS={'总帧数','帧总数','总段数','总块数','块总数','帧数量','块数量','分块数','帧数','块数','段数',
            'frame_count','framecount','frames','num_frames','number_of_frames','num_blocks','n_frames',
            'n_blocks','block_count','blockcount','blocks','segment_count','num_segments'}
BAD_COUNT=re.compile(r"(?:丢弃|丢失|损坏|缺失|收到的异常|被删|删除|漏掉|舍弃|去重后|筛出|检测出|剩下|跳过|重传|发送|传输|发出|已删|丢掉|出错|接收错误|错误的|丢弃的|丢失的|剔除的|保留的|删除的|已丢|丢|错|错误|丢包|误删|剔除|噪声|保留|无效|目标|信号|空|剩余|重复|每秒|每分钟|每组|每个|坏|有效|最大|最小|待检|异常|漏)\s*$")
KEY=r"(?:(?:总|全部|共有)?(?:帧|块|片段|段)(?:总数|数量|数)|分块数|(?:frame|block|segment)[_ ]?count|(?:number of|num|n)[_ ](?:frames|blocks|segments))"
COUNT=re.compile(rf"(?<![A-Za-z_]){KEY}\s*(?:一共|共有|共计|总共|合计|共|计|达到|为|是|=|:|有|等于)?\s*({_RAW})\s*(?:个|条)?(?:数据)?(?:帧|段|块|frames?|blocks?)?(?![a-zA-Z0-9.万千百亿])",re.I)
TOTAL=re.compile(rf"(?:一共|共计|总计|总共|共|合计|共含|(?:分|切|切分|划分|划|拆分|拆|分割|分解|分装|分拆)(?:成|为|作|了|成了)|包含)\s*(?:有|了)?\s*({_RAW})\s*(?:个|条)?(?:等长的?|相同长度的?|独立的?)?(?:数据|小|子|采样|片|信号|IQ)?(?:帧|块|段)(?!长|数(?!据)|号|/|率)")
BAD_AFTER=re.compile(r"\s*(?:%|/|每秒|至|到|或|~|—|[-+]\s*\d|点|个点|[毫微]?秒|[千兆吉]?赫|次|采样点|[kmg]?Hz|ms\b)",re.I)
def counts(text):
    for pattern in (COUNT,TOTAL):
        for m in pattern.finditer(text):
            if BAD_COUNT.search(text[:m.start()]) or BAD_AFTER.match(text[m.end():]):continue
            if re.search(r'(?:范围|介于|上限|下限|至少|最多|不超过|不少于|大于|小于|高于|低于|超过)\s*$',text[:m.start()]):continue
            try:yield count_value(m[1]),m[0]
            except (ValueError,InvalidOperation,KeyError):yield None,m[0]

# 只有涉及取样的过程才能使用“次/秒”。每秒传输、刷新、查询等不能当成采样率。
SEC=r"(?:每(?:一)?秒钟?|一秒钟?(?:内)?)"
ACT=r"(?:采样|取样|抽样|采集|采点|数字化采样)"
JOIN=r"\s*(?:速率|率|频率|速度)?\s*(?:是|为|约为|约|按|以|可达|:|=|在|设为|设成|用)?\s*"
EV=r"(?:次(?:采样|取样|抽样)?|个?(?:复数点|复采样点|复数采样点|复数样点|数据点|采样点|样点|IQ点|样本点|点))"
RATE=[
    # 抓取和读入还可能描述网络吞吐，明确出现采样点单位时才按采样率处理。
    re.compile(rf"{SEC}\s*(?:可|能|共|能够|可以)?\s*(?:抓取|抓到|读取|读入|接收|收集|取出|获取|得到|捕获|采得|采入|采到|采下|记录|写入)(?:了|到)?\s*({_RAW})\s*(?:个)?(?:复数点|复采样点|复数采样点|复数样点|I/?Q点|采样点|样点|样本点)",re.I),
    re.compile(rf"(?:{ACT}|采样器|采集卡|采样频次){JOIN}{SEC}\s*(?:钟)?(?:可|能|执行|进行|完成|共|总计|达到|高达|采集|采样|采|取|读入|记录|收取|取样|采集到|记录了|采了)?\s*({_RAW})\s*{EV}"),
    re.compile(rf"{SEC}\s*(?:可|能|共|一共|总计|支持|可以)?\s*(?:进行|执行|完成|做|实现|高达|共计)?\s*{ACT}\s*(?:了|到|共|为)?\s*({_RAW})\s*{EV}"),
    re.compile(rf"{SEC}\s*(?:可|能|执行|进行|完成|共|做)?\s*({_RAW})\s*(?:次(?:采样|取样|抽样)|个?采样点)"),
    re.compile(rf"(?:{ACT}){JOIN}({_RAW})\s*(?:个?(?:采样点|样点|点)|次|个?样本)\s*(?:/|每)\s*秒"),
    re.compile(rf"(?:采样率|取样率|采样频率|采样速度|采样速率|fs|sample[ _]?rate){JOIN}{SEC}\s*({_RAW})(?=\s*$)",re.I),
]
def standardize(text):
    if re.search(r'每(?:一)?秒|一秒|/秒',text):
        def replace(m):
            if re.match(r"\s*(?:至|到|或|~|—|[-+])",m.string[m.end():]):return m[0]
            try:return '采样率 '+format(value(m[1]),'f')+' Hz'
            except (ValueError,KeyError,InvalidOperation):return m[0]
        for pattern in RATE:text=pattern.sub(replace,text)
    return text

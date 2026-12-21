"""仅根据文字和明确的字段名提取 IQ 元数据，不调用信号分类器。"""

from 口语 import expand
from 字段语境 import COUNT_KEYS, HEDGE, clauses, counts, count_value, standardize, stated_role
import math
import re
import unicodedata
from decimal import Decimal, DecimalException

LABELS = {
    "high_value": "高价值信号",
    "high value": "高价值信号",
    "高价值": "高价值信号",
    "ordinary": "普通信号",
    "普通": "普通信号",
    "noise": "纯噪声",
    "噪声": "纯噪声",
    "只有噪声": "纯噪声",
    "纯噪音": "纯噪声",
    "背景噪声": "背景噪声",
    "review": "待复核",
    "目标信号": "目标信号",
    "普通信号": "普通信号",
    "高价值信号": "高价值信号",
    "纯噪声": "纯噪声",
    "含信号": "含信号",
}
SPLITS = {"train": "训练集", "validation": "验证集", "val": "验证集", "test": "测试集"}
MISSING = {
    "",
    "未提及",
    "未知",
    "无标签",
    "未标注",
    "待定",
    "无",
    "none",
    "null",
    "nan",
    "n/a",
    "-",
    "?",
}
NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
FREQ = r"(?:[kmg]?hz|[kmg]?s(?:a|ps)?/s|[kmg]?sps|千赫兹?|兆赫兹?|吉赫兹?|赫兹|万次/秒|次/秒)"
TIME = r"(?:毫秒|微秒|秒钟?|ms|[μu]s|s)"
UNITS = {
    "Hz": {
        "hz": 1,
        "赫兹": 1,
        "千赫": 1e3,
        "千赫兹": 1e3,
        "兆赫": 1e6,
        "兆赫兹": 1e6,
        "吉赫": 1e9,
        "吉赫兹": 1e9,
        "万次/秒": 1e4,
        "次/秒": 1,
    },
    "ms": {
        "s": 1000,
        "秒": 1000,
        "秒钟": 1000,
        "ms": 1,
        "毫秒": 1,
        "μs": 0.001,
        "us": 0.001,
        "微秒": 0.001,
    },
    "dB": {"db": 1},
}
for prefix, factor in (("", 1), ("k", 1e3), ("m", 1e6), ("g", 1e9)):
    for unit in ("hz", "sps", "s/s", "sa/s", "sps/s"):
        UNITS["Hz"][prefix + unit] = factor

# 只有具有明确语义的标签列才能写入标注。预测、处置、标签预览独立保存。
ALIASES = {
    "IQ文件": "file|filename|iq_file|文件|文件名|源文件|原始文件|输入|数据文件|path",
    "标注": "label|标签|标注|类别|真实标签|原始标签|truth|truth_label|真值|信号类别|分类标签|class|class_label|ground_truth",
    "预测标签": "predicted_label|prediction|预测标签|预测类别",
    "处置": "判决|处置|final|清洗结果|处理结果",
    "波形": "family|waveform|波形|信号类型|signal_type",
    "调制": "modulation|调制|调制方式",
    "数据划分": "split|数据划分|数据集划分",
    "设备": "device|device_id|设备名称|设备|设备编号|设备型号",
    "采集时间": "timestamp|capture_time|采集时间|采集日期",
    "采集地点": "location|采集地点|采集位置",
    "片段": "segment|片段|片段号",
    "帧号": "frame|frame_id|帧号",
    "块号": "block|block_id|块号",
    "起点": "start|start_sample|起点|原始起点(含)",
    "终点(不含)": "stop|stop_sample|终点不含|终点(不含)",
    "终点(含)": "原始终点(含)|终点(含)",
    "块长(点)": "blocksamples|block_samples|每块点数|帧长|segment_samples|块长",
    "总点数": "samples|总点数|iq点数|total_samples",
    "块数": "blocks|blockcount|块数|帧数",
    "含信号块数": "signalblocks|含信号块数",
    "标签预览": "labelspreview|标签预览",
    "干扰情况": "interference|干扰情况",
    "标注序列": "labels|标签序列",
    "描述模型": "model|模型说明",
    "信号状态": "信号状态",
    "峰值频率Hz": "carrier_hz",
    "参考载频Hz": "expected_carrier_hz",
    "保留文件": "retained_file",
    "信号名称": "信号名称|signal_name",
    "记录编号": "record_id|sample_id|记录编号|样本编号",
}
FIELDS = {name: dest for dest, names in ALIASES.items() for name in names.split("|")}
# 表头约定的量纲与正文中的单位都可使用。缺少量纲时不猜。
MEASURES = [
    (
        "采样率Hz",
        "Hz",
        FREQ,
        r"采样频率|采样率|采样速率|采样(?:这项|这一栏)?(?:填|用|设)的|sampling\s*rate|sample[ _]?rate|fs",
        "fs|fs_hz|samplerate|sample_rate_hz|sampling_rate_hz|采样率hz|采样频率hz",
    ),
    (
        "中心频率Hz",
        "Hz",
        FREQ,
        r"射频中心频率|中心频率|中心频点|射频中心|中心(?=调|设)|center[ _]?frequency|fc",
        "fc|fc_hz|center_hz|center_frequency_hz|中心频率hz",
    ),
    ("带宽Hz", "Hz", FREQ, r"占用带宽|带宽|bandwidth|bw", "bw_hz|bandwidth_hz|带宽hz"),
    ("设定信噪比dB", "dB", "db", r"标称信噪比|设定信噪比", "snrdb|标称信噪比db|设定信噪比db"),
    ("信噪比dB", "dB", "db", r"信噪比|snr", "snr|snr_db|信噪比db"),
    (
        "实测信噪比dB",
        "dB",
        "db",
        r"实测信噪比|实测\s*snr|measured[ _]snr",
        "measured_snr_db|实测信噪比db",
    ),
    (
        "时长ms",
        "ms",
        TIME,
        r"总时长|持续时间|持续时长|采集时长|记录时长|时长|duration|持续了?|录(?:制|下|取)?了|采集了|采了|截取了",
        "duration_ms|时长ms|总时长毫秒|durationms",
    ),
    (
        "每块时长ms",
        "ms",
        TIME,
        r"每帧时长|每块时长|每帧|每块|帧时长|块时长|帧长|块长",
        "blockms|block_ms|每块时长ms",
    ),
]
UNIT_KEYS = {
    "duration_s": ("时长ms", "ms", "s"),
    "连续时长秒": ("时长ms", "ms", "s"),
    "每帧微秒": ("每块时长ms", "ms", "us"),
}
for field, unit, _, _, keys in MEASURES:
    for key in keys.split("|"):
        UNIT_KEYS[key] = (field, unit, unit)
    for suffix in UNITS[unit]:
        for prefix in {
            "采样率Hz": "采样率|fs",
            "中心频率Hz": "中心频率|fc",
            "带宽Hz": "带宽|bw",
            "时长ms": "时长|duration",
            "每块时长ms": "每块时长|每帧时长",
            "设定信噪比dB": "设定信噪比",
            "信噪比dB": "信噪比|snr",
            "实测信噪比dB": "实测信噪比",
        }.get(field, "").split("|"):
            UNIT_KEYS[prefix + "(" + suffix + ")"] = (field, unit, suffix)
            UNIT_KEYS[prefix + "_" + suffix] = (field, unit, suffix)
            UNIT_KEYS[prefix + suffix] = (field, unit, suffix)


for k,ds in {
    "采样率Hz":["sampling_rate","sample_rate","sampleratehz","samplingfrequencyhz","sampling_frequency_hz","采样速度hz"],
    "中心频率Hz":["centerfrequencyhz","centre_frequency_hz","center_freq_hz","rf_center_hz"],
    "时长ms":["length_ms","record_ms","capture_duration_ms"],
    "带宽Hz":["bandwidthhz","channel_bw_hz"],
    "信噪比dB":["signal_to_noise_db","snr(db)"]}.items():
    unit="Hz" if k.endswith("Hz") else ("ms" if k.endswith("ms") else "dB")
    for alias in ds: UNIT_KEYS[alias]=(k,unit,unit)
for alias,field in {"file_name":"IQ文件","iq_filename":"IQ文件","原文件名":"IQ文件","source_file":"IQ文件","sample_count":"总点数","frame_samples":"块长(点)","block_index":"块号","预测结果":"预测标签","pred_label":"预测标签","true_label":"标注","人工标签":"标注","receiver_id":"设备"}.items():
    FIELDS[alias]=field

for alias in COUNT_KEYS:
    FIELDS[alias]="块数"
for prefix in ("sample rate","sample_rate","sampling_rate","sampling rate","samplingfrequency","取样率","采样速度","采样频率","采样速率","取样频率"):
    for suffix in ("hz","khz","mhz","ghz","sps","ksps","msps","ksa/s","msa/s"):
        for alias in (prefix+"("+suffix+")", prefix+"_"+suffix,prefix+"["+suffix+"]",prefix+suffix):
            UNIT_KEYS[alias]=("采样率Hz","Hz",suffix)
for alias,field in {"frame_index":"帧号","frame_no":"帧号","block_no":"块号","truthlabel":"标注","predictedlabel":"预测标签",
                    "groundtruth":"标注","actual_label":"标注","人工标注":"标注","模型预测":"预测标签","model_label":"预测标签",
                    "fs[hz]":"采样率Hz","frame_length":"块长(点)","block_size":"块长(点)","samples_per_frame":"块长(点)",
                    "samples_per_block":"块长(点)","总采样点数":"总点数","总采样数":"总点数","iq_path":"IQ文件"}.items():
    if alias=="fs[hz]":UNIT_KEYS[alias]=("采样率Hz","Hz","hz")
    else:FIELDS[alias]=field
NOTE_KEYS_EXTRA={"comment","comments","memo","remarks","附注","采样备注","补充说明","文本说明"}
def normalize(value):
    s = unicodedata.normalize("NFKC", str(value)).replace("−", "-").replace("﹣", "-")
    s = re.sub(r"[\ufeff\u200b-\u200d\u2060\x00-\x08\x0b-\x1f\x7f]", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def number(value, unit, suffix):
    factor = UNITS[unit].get(suffix.lower())
    if factor is None:
        raise ValueError("单位无法确定")
    v = Decimal(value) * Decimal(str(factor))
    if not math.isfinite(float(v)) or (unit != "dB" and v <= 0):
        raise ValueError("数值超出范围")
    return int(v) if v == v.to_integral_value() else float(v)


def warn(row, message):
    if message not in row["问题"]:
        row["问题"].append(message)


def put(row, field, value, evidence):
    if value is None or str(value).strip().lower() in MISSING:
        return
    if field in ("标注", "预测标签"):
        value = str(value)
    if isinstance(value, str):
        value = value.strip()
        if field not in ("IQ文件", "保留文件"):
            value = normalize(value)
        if field in ("标注", "预测标签"):
            value = LABELS.get(value.lower(), value)
        if field == "数据划分":
            value = SPLITS.get(value.lower(), value)
    fields = row["字段"]
    values = row["依据"].setdefault(field, [])
    if evidence not in values:
        values.append(evidence)
    if field in fields and value != fields[field]:
        fields[field] = None
        warn(row, field + "存在冲突，已留空")
    else:
        fields[field] = value


def measurement(row, field, value, unit, suffix, evidence):
    try:
        put(row, field, number(value, unit, suffix), evidence)
    except (DecimalException, OverflowError, ValueError):
        warn(row, field + "的数值或单位异常：" + evidence)


NOTE_KEYS = NOTE_KEYS_EXTRA | {"说明", "备注", "description", "note", "notes", "text", "采集说明", "采集备注", "文本"}


def structured(row, obj):
    if "类别" in obj and any(k in obj for k in ("标签","真实标签","标注","label")):
        obj=dict(obj)
        put(row,"原表类别",obj.pop("类别"),"类别")
    params = obj.get("params")
    if isinstance(params, dict):
        # 仅取与当前任务有关的嵌套字段。
        structured(
            row,
            {
                k: v
                for k, v in params.items()
                if k in ("model", "modulation", "bw_hz", "measured_snr_db")
            },
        )
    # 先读明确的列，再读备注，避免 JSON 属性和 CSV 列的次序影响处理结果。
    for rawkey, v in sorted(obj.items(), key=lambda item: normalize(item[0]).lower() in NOTE_KEYS):
        key = normalize(rawkey).lower()
        if (
            key == "path"
            and obj.get("fileName")
            and str(v).replace("\\", "/").rsplit("/", 1)[-1] == obj["fileName"]
        ):
            continue
        if key == "labels" and isinstance(v, list):
            if all(isinstance(i, (str, int, float)) for i in v):
                put(row, "标注序列", v, "labels")
            continue
        if v is None or isinstance(v, (list, dict)) or str(v).strip().lower() in MISSING:
            continue
        evidence = f"{rawkey} = {v}"
        if key in COUNT_KEYS:
            try:
                put(row,"块数",count_value(normalize(v)),evidence)
            except (KeyError,ValueError,DecimalException):
                warn(row,"帧块总数未明确，已留空："+evidence)
            continue
        if key in FIELDS:
            field = FIELDS[key]
            if field == "波形" and key == "信号类型" and str(v).lower() in LABELS:
                field = "标注"
            if field in ("标注","预测标签") and (HEDGE.search(str(v)) or UNSURE.search(str(v)) or "?" in normalize(v)):
                warn(row,"标签尚未确定，已留空："+evidence)
                continue
            if field in ("标注", "预测标签") and str(v) in ("0", "1", "2"):
                warn(row, "数字标签保留原编码，类别需对照标注规范")
            if (
                field in (*NUMBER_FIELDS, "起点", "终点(含)", "终点(不含)", "总点数", "含信号块数")
                and str(v).isdecimal()
            ):
                v = int(v)
            put(row, field, v, evidence)
        elif key in UNIT_KEYS:
            dest, unit, default = UNIT_KEYS[key]
            if key == "snr_db" and isinstance(params, dict) and "snr_applicable" in params:
                dest = "设定信噪比dB"
            m = re.fullmatch(rf"({NUM})\s*([a-zA-Zμ/\u4e00-\u9fff]*)", normalize(v))
            if m:
                measurement(row, dest, m[1], unit, m[2] or default, evidence)
            else:
                warn(row, "数值无法解析：" + evidence)
        elif key in NOTE_KEYS:
            free_text(row, str(v))
        elif key in ("采样率", "中心频率", "带宽", "时长", "信噪比", "duration", "每帧时长", "每块时长"):
            free_text(row, evidence)
    if isinstance(params, dict) and params.get("snr_applicable") is False:
        val = row["字段"].pop("设定信噪比dB", None)
        if val is not None:
            put(row, "分组档位dB", val, "snr_applicable=false，原 snr_db 仅作分组")
            row["依据"].pop("设定信噪比dB", None)
        put(row, "信噪比说明", "不适用", "snr_applicable=false")


# 支持中文叙述中夹杂的英文缩写，避免把频偏、调制频率等当成射频中心。
SEP = r"\s*(?:(?:设置|设定)?(?:为|是|约为|约|=|:|设[在为]|取|在|调(?:到|至)了?|(?:修正|更正|改|变更|调整)为|换成|换为|设置成))?\s*"
UNSURE = re.compile(
    r"(?:暂且|姑且|据称|尚不能确定|大致像|尚无定论|尚不明确|暂时归为|暂时按|暂列|暂记|暂时标为|临时视为|尚待|未经证实|据说|没定|待查|还在查|很像|看上去像|看着像|好似|还没核实|未核准|不一定是|似是|疑为|有可能|暂按|暂视为|还不能|不能认定|有点像|待确认|未证实|没法确定|我猜|感觉像|初步推断|拟将|预计|预定|打算|并非|不是|不为|不含|非纯噪声|非高价值|非普通信号|疑似|可能|待确认|待核实|未确认|无法确定|不确定|未核实|暂定|或许|预计|例如|示例|不是指|原定|更正前|计划|假设|假如|如果|未经确认|可能为|未必|无法判断|不含|尚未确定|也许|大概|猜测|估计|好像|仿佛|似乎|怀疑|推测|应该是|看起来像|像是|不排除|尚未核实|未证实|是不是|拿不准|搞不清|说不准|不能确定|待判定|初步认为|或为|打算|拟改|请勿|不要把|暂不|先别|待定|[吗么]$)"
)
FILE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:[A-Za-z]:[\\/])?(?:[\w.+()\-]+[\\/])*[\w.+()\-]+\.(?:mat|npz|npy|iq|bin|dat|wav|sigmf-data)(?![A-Za-z0-9.])"
)
SEG = re.compile(r"第\s*(\d+)\s*(?:到|至|~|-|—)\s*(\d+)\s*(?:点|个采样点)\s*([A-Za-z]\d*)?")
TEXT_LABEL = re.compile(
    r"(高价值信号|普通信号|目标信号|纯噪声|纯噪音|只有噪声|含信号|(?<![a-zA-Z_])(?:high_value|ordinary|noise))(?![a-zA-Z_])",
    re.I,
)
ATTR = [
    (
        "采集时间",
        r"(?:采集时间|采集日期|采集于|记录时间|^时间|timestamp)"
        + SEP
        + r"(\d{4}[-年/.]\d{1,2}[-月/.]\d{1,2}日?(?:[T ]\d{1,2}:\d\d(?::\d\d(?:\.\d+)?)?)?)",
    ),
    ("采集地点", r"(?:采集地点|采集位置|采集站点|站点|地点|location)" + SEP + r"([^,。;、\s]{1,40})"),
    (
        "设备",
        r"(?:设备编号|设备型号|设备名称|设备号|采集设备|接收机型号|接收机编号|设备|device(?:_id)?|使用)"
        + SEP
        + r"([a-zA-Z0-9][a-zA-Z0-9_.\-/]*)",
    ),
    ("设备", r"(?<![a-zA-Z0-9_.-])([a-zA-Z][a-zA-Z0-9_-]*\d[a-zA-Z0-9_-]*)\s*(?:这台|这部|这套)?(?:接收机|采集卡|采集器|接收器)"),
    ("记录编号", r"(?:记录编号|样本编号|record_id|sample_id)" + SEP + r"([a-zA-Z0-9_./-]+)"),
    ("帧号", r"第\s*(\d+)\s*帧"),
    ("帧号", r"(?:帧序号|帧号|frame_id)" + SEP + r"(\d+)"),
    ("块号", r"第\s*(\d+)\s*块"),
    ("块号", r"(?:块序号|块号|block_id)" + SEP + r"(\d+)"),
    (
        "块长(点)",
        r"(?:每帧|每块|每段点数|帧长|块长|blockSamples)"
        + SEP
        + r"(\d+)\s*(?:个)?(?:采样点|点)?(?![.\da-zA-Z])",
    ),
    ("总点数", r"(?:总点数|总采样点数|采样点数|IQ点数|共计|共)" + SEP + r"(\d+)\s*(?:个)?(?:采样点|点)"),

    ("总点数", r"(?:总采样点数|总点数|采样点数|IQ点数)" + SEP + r"(\d+)(?=\s*(?:$|[;；,，。]))"),
    ("波形", r"(?:波形|信号类型|family|waveform)\s*(?:为|是|:|=|\s)\s*([\w+.-]{1,50})"),
    ("信号名称", r"(?:信号名称|signal_name)" + SEP + r"([\w+.-]{1,50})"),
    ("调制", r"(?:调制方式|调制类型|modulation)" + SEP + r"([a-zA-Z0-9_+\-/]+)"),
]
NUMBER_FIELDS = ("帧号", "块号", "块长(点)", "总点数", "块数")


def _literal(row, raw):
    text = normalize(raw)
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    # 把表头样式的“采样率(MHz)=2”还原成可统一处理的“采样率=2 MHz”。
    text = re.sub(rf"(?i)\(({FREQ}|{TIME}|db)\)\s*[:=]?\s*({NUM})", r"=\2 \1", text)
    for frag in re.split(r"[,。；;！!\n、]+", text):
        frag = frag.strip()
        if not frag:
            continue
        named = re.search(
            r'(?i)(?:文件名|文件|file(?:name)?)\s*[:=]\s*["“]?([^"”]*?\.(?:mat|npz|npy|iq|bin|dat|wav|sigmf-data))\b',
            frag,
        )
        if named:
            put(row, "IQ文件", named[1].strip(), named[0])
            frag = frag[: named.start()] + " " + frag[named.end() :]
        for m in FILE.finditer(frag):
            path = re.sub(
                r"^(?:请帮我看下这条|本次采集文件|采集文件|数据文件|文件名|原始文件|采集了|记录了|已上传|请查收|请处理|收到|采集|附件|对应|关于|本次使用|本次|样本|文件)(?:为|是)?(?=[A-Za-z0-9])",
                "",
                m[0],
            )
            put(row, "IQ文件", path, m[0])
        if re.search(
            r"^(?:请|麻烦|帮我|记得|务必|需要).{0,12}(?:删除|筛选|保留|清除|剔除|改成|设为|设置成|标记为|修改为)",
            frag,
        ):
            continue
        if UNSURE.search(frag) or HEDGE.search(frag) or "?" in frag:
            if TEXT_LABEL.search(frag) or re.search(
                r"标签|频率|采样|[fF][cs]\b|信噪比|SNR|调制|类型|带宽|噪声|信号", frag
            ):
                warn(row, "措辞不确定或有否定，请查原文：" + frag[:100])
            continue
        frag = FILE.sub(" ", frag)
        for name, pattern in [
            ("编号基准", r"采样点编号从\s*(\d+)\s*开始"),
            ("噪声标定门限", rf"噪声标定门限\s*[:=]\s*({NUM})"),
            ("判决得分", rf"(?:^|[\s帧块])得分\s*[:=]?\s*({NUM})"),
        ]:
            m = re.search(pattern, frag)
            if m:
                put(row, name, int(m[1]) if name == "编号基准" else float(m[1]), m[0])
        seg = SEG.search(frag)
        if seg:
            put(row, "起点", int(seg[1]), seg[0])
            put(row, "终点(含)", int(seg[2]), seg[0])
            put(row, "片段", seg[3], seg[0])
        for dest, unit, units, keys, _ in MEASURES:
            pat = rf"(?<![A-Za-z_])(?:{keys})(?![A-Za-z_]){SEP}({NUM})\s*({units})?(?![a-zA-Z0-9.])"
            for m in re.finditer(pat, frag, re.I):
                if dest == "时长ms" and not m[2] and re.match(r"(?:[万千百]?个?)?(?:采样)?点", frag[m.end():]):
                    continue
                if dest == "时长ms" and re.search(
                    r"(每帧|每块|帧|块|干扰|丢帧|中断|延迟|空闲|处理|运行|等待|下载|传输|拷贝|上传|计算|训练|保存|推理|耗费)$", frag[: m.start()]
                ):
                    continue
                if dest == "信噪比dB" and re.search(
                    r"(?:实测|设定|标称|measured[ _])\s*$", frag[: m.start()], re.I
                ):
                    continue
                if not m[2]:
                    if dest == "每块时长ms" and re.match(r"\s*(个)?(采样)?点", frag[m.end() :]):
                        continue
                    warn(row, dest + "缺少单位：" + m[0].strip())
                elif re.match(r"\s*(?:到|至|~|[-—/或])\s*[+\-]?\d", frag[m.end() :]):
                    warn(row, dest + "为范围或备选值，已留空：" + frag)
                else:
                    measurement(row, dest, m[1], unit, m[2], m[0])
        for quantity, evidence in counts(frag):
            if quantity is None:
                warn(row,"无法确认总数："+evidence)
            else:
                put(row,"块数",quantity,evidence)
        if "块数" not in row["字段"] and re.search(r"(?:帧数|块数|总段数|分块数|frame_count|block_count).{0,10}\d",frag,re.I):
            warn(row,"出现数量描述，无法确认总块数："+frag[:100])
        for field, pattern in ATTR:
            for m in re.finditer(pattern, frag, re.I):
                if field == "块长(点)" and re.match(
                    r"\s*(?:[μu]?s|ms|毫秒|微秒|秒)", frag[m.end() :], re.I
                ):
                    continue
                if (
                    field == "设备"
                    and m[0].startswith("使用")
                    and not re.match(r"\s*(设备|接收机|采集卡)", frag[m.end() :])
                ):
                    continue
                if field == "波形" and m[1] in LABELS:
                    continue
                put(row, field, int(m[1]) if field in NUMBER_FIELDS else m[1], m[0])
        for m in re.finditer(
            r"(?:干扰(?:情况)?\s*[:=]\s*(?:无|有|轻微|较强|严重)|无明显干扰|(?:未发现|未见|没有|未检测到|无)(?:明显)?干扰|存在(?:短时|间歇性|明显|持续)?干扰|有(?:短时|间歇性|明显|持续)?干扰|短时干扰|间歇性干扰|丢帧|削顶|数据缺失)",
            frag,
        ):
            if re.search(r"(?:未发现|没有|未见|无|不存在|未检测到)\s*$", frag[: m.start()]):
                continue
            put(row, "干扰情况", m[0], m[0])
        explicit = re.compile(
            r"(真实标签|原始标签|预测标签|模型标签|预测类别|模型判断结果|机器判断结果|系统判定结果|机器标签|标签|标注|信号类别|类别|predicted_label|truth_label|label)"
            r"\s*(?:(?:为|是|:|=)\s*|\s+)([\w.-]{1,40})",
            re.I,
        )
        # 对“标签 0（纯噪声）”同时记录编码和明确写出的含义。
        for m in list(explicit.finditer(frag))[::-1]:
            tag = m[2].rstrip(".")
            if tag in ("准","准绳","主","准则","参考","依据","优先","标准","最终依据"):
                continue
            target = "预测标签" if m[1].lower() in ("预测标签", "模型标签", "预测类别", "模型判断结果","机器判断结果","系统判定结果","机器标签","predicted_label") else "标注"
            # “算法给出的标签”与“人工给出的标签”中的裸字段名相同，按所属主体分流。
            if m[1] in ("标签","类别","信号类别","标注","label"):
                target=stated_role(frag[:m.start()]+m[1]) or target
            meaning = re.match(r"\s*\(\s*([\w ]+?)\s*\)", frag[m.end():])
            if tag.isdecimal() and meaning and meaning[1].lower() in LABELS:
                end = m.end() + meaning.end()
                put(row, target + "编码", tag, frag[m.start():end])
                put(row, target, meaning[1], frag[m.start():end])
                frag = frag[:m.start()] + " " + frag[end:]
                continue
            if tag.isdecimal() or tag.lower() in LABELS or not TEXT_LABEL.search(tag):
                put(row, target, tag, m[0])
                frag = frag[:m.start()] + " " + frag[m.end():]
                if tag.isdecimal():
                    warn(row, "数字标签保留原编码，类别需对照标注规范")
        for m in TEXT_LABEL.finditer(frag):
            prefix = frag[: m.start()]
            if re.search(
                r"(?:(?:机器|模型|系统|算法|程序|分类器)(?:自动)?(?:预测|推断|判别|判断|判定|判为|输出|识别|分类)(?:结果)?|系统预测|模型猜测|机器分类|模型输出为|模型识别|网络判|算法判|自动分类为|算法结果为|机器判为|模型判为|模型认为|输出|预测|模型给|算法给|判为|识别为|判断为|初判|判定为|判成|判作|预判)", prefix
            ):
                target = "预测标签"
            elif re.search(r"(预测|识别|模型|初判)标签\s*[:=为是]?\s*$", prefix):
                target = "预测标签"
            else:
                target = "标注"
            target = stated_role(prefix) or target
            if re.search(r"(?:加入|添加|叠加|加上|混入|\+)\s*$", prefix):
                continue
            put(row, target, "纯噪声" if m[0] == "只有噪声" else m[0], m[0])
        for m in re.finditer(rf"({NUM})\s*dB\s*(?:的\s*)?(?:SNR|信噪比)", frag, re.I):
            measurement(row, "信噪比dB", m[1], "dB", "dB", m[0])
        if re.search(
            r"(?:加噪声|加噪|[+] *噪声|含噪|叠加了?噪声|混入了?噪声|带噪)", frag
        ) and not re.search(r"(未|没有|无|不)(?:加噪|含噪|带噪|叠加|混入)", frag):
            put(row, "信号状态", "带噪", frag)
        if re.search(r"(第\s*\d+\s*[帧块]|判决|处理结果|处置|清洗结果)", frag):
            for m in re.finditer(r"待复核|剔除|保留|删除", frag):
                put(row, "处置", m[0], m[0])

# V2 只在备注、说明等自由文本中使用语境判断。明示的结构化字段仍由 structured 提取。
_BACKGROUND = re.compile(
    r"(?:明天|今晚|下周|今天|开会|组会|会上|周[一二三四五六日])(?:再|来|一起|主要|会)?(?:聊|讲|讨论|学习|说说|研究|分析一下)|如何理解|举例|例题|课件|教程|培训|讲课|上课|课堂|课上|讨论课|讲义|幻灯片|名词解释|"
    r"什么(?:是|叫)|定义|概念|复习|标注规范|讨论.{0,16}(?:区别|差别)|"
    r"(?:报告|论文|演讲|讨论)的?(?:题目|标题|主题)|如何(?:区分|判别|识别|判断|标注)|"
    r"主题为|主题是|议程|教学|示范|模板|示例"
)
_REQUEST = re.compile(r"(?:请|麻烦|记得|帮我|不要|别).{0,22}(?:标[记注]?[为成]|设为|设置为|设置成|设成|填写|改写|添加|重标|修改|更正|更改|改成|改为|取消|撤|删除|筛选|保留|清除|剔除)")
_CANCEL = re.compile(r"撤[销回]|取消|作废|不再使用|移除|删去|去掉")
_REVISE = re.compile(r"换成|换为|改至|更正为|修正为|纠正为|改为|改成|变更为|更新为|调整为|最终(?:确定|确认|为|标签|标注|采样率)")
_KIND = {
    "预测标签": re.compile(r"预测标签|模型标签|预测类别|预测结果"),
    "标注": re.compile(r"标签|标注|类别"),
    "采样率Hz": re.compile(r"采样(?:速率|率|频率)|\bfs\b",re.I),
    "中心频率Hz": re.compile(r"中心频率|中心频点|\bfc\b",re.I),
    "信噪比dB": re.compile(r"信噪比|\bsnr\b",re.I),
    "时长ms": re.compile(r"时长|持续时间|录制时间"),
    "带宽Hz": re.compile(r"带宽|\bbw\b",re.I)
}
_PER_SECOND = re.compile(
    rf"(?:每秒钟?|一秒钟?)\s*(?:(?:采样|采集|采|记|取)(?:了|到|取)?)?\s*"
    rf"({NUM})\s*([千百亿万]?)\s*(?:个)?(?:采样点|样点|点|次采样)"
)
_MAG = {"":1, "百":100, "千":1000, "万":10000, "亿":100000000}
_DIM = re.compile(r"\d\s*(?:[kmg]?hz|[kmg]?sa?/s|[μum]?s|[毫微]?秒|[千兆吉]?赫兹?|db)(?![a-z])",re.I)
_METRICS = {"采样率Hz","中心频率Hz","时长ms","每块时长ms","带宽Hz","信噪比dB","设定信噪比dB","实测信噪比dB"}


def free_text(row, raw):
    """按分句读取，局部过滤背景描述。单独处理明确撤回和修正，未说明新旧关系则保留原冲突逻辑。"""
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", normalize(raw))
    previous = None
    existing = set(row["字段"])
    for frag in clauses(text):
        frag = frag.strip()
        if not frag:
            continue
        words = FILE.sub("",frag)
        if _BACKGROUND.search(words) or _REQUEST.search(words):
            previous = None
            continue
        if not (UNSURE.search(words) or HEDGE.search(words) or "?" in words):
            # 文件名不参加数字和单位规范化，依据保留用户原文。
            oldfrag=frag
            pieces=[]; tail=0
            for token in FILE.finditer(frag):
                pieces.extend([expand(standardize(frag[tail:token.start()])),token[0]])
                tail=token.end()
            pieces.append(expand(standardize(frag[tail:])))
            frag="".join(pieces)
            words=FILE.sub("",frag)
        else:
            oldfrag=frag
        subject = next((key for key, pattern in _KIND.items() if pattern.search(words)),None)
        cancel = _CANCEL.search(words)
        revision = _REVISE.search(words)
        uncertain = bool(HEDGE.search(words) or UNSURE.search(words) or "?" in words or re.search(r"尚未|先按|先假定|未决定|不太像|待核对|未经核实",words))
        if cancel and re.search(r"(?:没有|未被|不会|没有被|不曾|尚未|无需|未|无须|不必|没|不)(?:撤销|撤回|取消|作废|删除|移除)",words):
            previous = None
            continue
        if not uncertain and cancel and subject:
            if subject in existing:
                warn(row, "表格与备注的撤销说明不一致，请回查原始" + subject)
            for key in (subject,subject+"编码"):
                row["字段"].pop(key,None)
                if key in row["依据"]:
                    row["依据"][key].append(frag)
            warn(row,subject+"已撤销，未输出该项")
            previous = None
            continue

        # 用小范围临时结果读取本句。后句可以明确撤销前文，不允许猜测语气覆盖确定值。
        current={"字段":{}, "依据":{}, "问题":[]}
        if uncertain:
            if revision or cancel:
                warn(row, "修订或撤销尚未确认：" + frag[:95])
            if not UNSURE.search(words) and not HEDGE.search(words) and "?" not in words:
                warn(row,"尚未确定，请核对原文："+frag[:90])
                previous = None
                continue
            _literal(current,frag)
        else:
            if revision and not subject and previous in _KIND:
                suffix = words[revision.end():].strip()
                if previous in _METRICS and re.fullmatch(rf"{NUM}\s*(?:{FREQ}|{TIME}|dB)",suffix,re.I):
                    plain = previous.removesuffix("Hz").removesuffix("ms").removesuffix("dB")
                    _literal(current,plain+" "+suffix)
                    for k in current["依据"]:
                        current["依据"][k]=[frag]
                    subject=previous
                elif previous in ("标注","预测标签") and suffix.lower() in LABELS:
                    put(current,previous,suffix,frag)
                    subject=previous
            if not current["字段"]:
                per_second = _PER_SECOND.search(words)
                if per_second:
                    q = per_second[1]
                    try:
                        rate = Decimal(q)*_MAG[per_second[2]]
                        measurement(current,"采样率Hz",str(rate),"Hz","Hz",per_second[0])
                    except DecimalException:
                        warn(current,"采样率数值异常")
                _literal(current,frag)
            if "采样率Hz" not in current["字段"] and re.search(r"(?:每秒|一秒|/秒).{0,16}\d|\d.{0,8}/秒",words) and re.search("采样|取样|采集|样点",words):
                warn(current,"无法确认每秒采样量，请检查单位："+oldfrag[:95])
            if _DIM.search(words) and not _METRICS.intersection(current["字段"]) and not current["问题"] and not re.search(
                r"程序|运行|等待|拷贝|上传|下载|计算|处理耗时|推理|传输|导出", words
            ):
                warn(current,"发现带单位的数字，字段含义待核对："+frag[:95])
        for message in current["问题"]:
            warn(row,message)
        for key,value in current["字段"].items():
            evidence=[oldfrag] if oldfrag!=frag else current["依据"].get(key,[frag])
            explicit_change = revision and (subject==key or (subject is None and key==previous))
            if key in row["字段"] and explicit_change and not uncertain and value is not None:
                if key in existing:
                    # 明确的结构化字段与备注中的修订意见不一致时，保留普通冲突校验。
                    warn(row,key+"的修订涉及表格原值，请回查")
                else:
                    row["字段"].pop(key,None)
                    row["字段"].pop(key+"编码",None)
                    warn(row,key+"采用了明确更正的值")
            if value is None:
                row["字段"][key]=None
                row["依据"].setdefault(key,[]).extend(evidence)
            else:
                for piece in evidence:
                    put(row,key,value,piece)
        candidates=[k for k in current["字段"] if k in _KIND]
        previous=candidates[0] if len(candidates)==1 else None


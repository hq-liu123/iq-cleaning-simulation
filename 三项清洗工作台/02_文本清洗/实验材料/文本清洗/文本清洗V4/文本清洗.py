"""批量提取 IQ 说明与标签。默认处理“待清洗”，不写入输入目录。"""

import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from 提取规则 import FILE, SEG, free_text, normalize, structured, warn

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent.parent
DEMO = [
    "循环谱清洗_从零实验/我的混合记录/片段标签.txt",
    "循环谱清洗_从零实验/我的混合记录/门限对比结果.txt",
    "Java生成_无标签IQ_20261202/数据清单.csv",
    "仿真实验/载频标签清洗/结果/ACP_300帧_负5dB_20261128/frame_labels.csv",
    "第一轮数据清洗仿真实验/通信_混合_3_清洗实验/结果/实验汇总.json",
    "第二轮房仿真实验/Starlink_mixed_SNR_5dB_清洗实验/结果/实验汇总.json",
    "新版IQ生成与清洗_20261208/生成记录.json",
    "MenSAD_民用合成IQ/数据/开发与测试/dataset.json",
    "MenSAD_民用合成IQ/数据/仅开集测试/dataset.json",
]
EXTENSIONS = {".csv", ".tsv", ".txt", ".md", ".json", ".jsonl", ".log"}
PREFERRED = [
    "IQ文件",
    "帧号",
    "块号",
    "片段",
    "标注",
    "预测标签",
    "处置",
    "波形",
    "调制",
    "采样率Hz",
    "中心频率Hz",
    "带宽Hz",
    "设定信噪比dB",
    "实测信噪比dB",
    "时长ms",
    "信号状态",
    "干扰情况",
    "数据划分",
    "起点",
    "终点(含)",
    "终点(不含)",
    "采集时间",
    "采集地点",
    "设备",
]


def read_text(path):
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("gb18030")


def paragraphs(text):
    """空行、下一份文件、下一帧或下一条范围标签开新记录，保留原行号。"""
    lines = []
    start = 0
    has_file = False
    for i, raw in enumerate(text.splitlines() + [""], 1):
        line = normalize(raw)
        is_file = bool(FILE.search(line))
        boundary = (
            not line
            or (has_file and is_file)
            or SEG.match(line)
            or re.match(r"^第\s*\d+\s*[帧块]", line)
        )
        if lines and boundary:
            yield f"行 {start}" if start == i - 1 else f"行 {start}–{i - 1}", "\n".join(lines)
            lines = []
            has_file = False
        if line:
            if not lines:
                start = i
            lines.append(raw)
            has_file = has_file or is_file


def json_records(data):
    if isinstance(data, dict) and "records" in data:
        data = data["records"]
        if not isinstance(data, list):
            raise ValueError("records 应为记录数组")
    if not isinstance(data, list):
        data = [data]
    for index, item in enumerate(data, 1):
        if not isinstance(item, dict):
            yield f"记录 {index}", ("JSON 记录异常，应为对象", json.dumps(item, ensure_ascii=False))
            continue
        response = item.get("response")
        if isinstance(response, dict) and isinstance(response.get("files"), list):
            plan = response.get("plan")
            if not isinstance(plan, dict):
                plan = {}
            if not response["files"]:
                yield f"批次 {index}", ("批次缺少文件记录", json.dumps(item, ensure_ascii=False))
            for j, info in enumerate(response["files"], 1):
                if not isinstance(info, dict):
                    yield f"批次 {index} / 文件 {j}", ("文件记录异常", json.dumps(info, ensure_ascii=False))
                    continue
                meta = {
                    k: plan[k]
                    for k in ("sampleRate", "blockMs", "totalSamples", "seconds", "link")
                    if k in plan
                }
                yield f"批次 {index} / 文件 {j}", {"plan": meta, "file": info}
        else:
            yield f"记录 {index}", item


def invalid_number(value):
    raise ValueError(f"无效 JSON 数值 {value}")


def records(text, ext):
    if ext == ".json":
        yield from json_records(json.loads(text, parse_constant=invalid_number))
    elif ext == ".jsonl":
        for i, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    obj = json.loads(line, parse_constant=invalid_number)
                    if not isinstance(obj, dict):
                        raise ValueError("每行应为一个对象")
                    yield f"行 {i}", obj
                except ValueError as exc:
                    yield f"行 {i}", ("JSON 行异常：" + str(exc), line)
    elif ext in {".csv", ".tsv"}:
        reader = csv.DictReader(
            io.StringIO(text, newline=""), delimiter="\t" if ext == ".tsv" else ",", strict=True
        )
        names = reader.fieldnames or []
        if len(set(names)) != len(names):
            raise ValueError("有重名列，请先区分列名")
        for obj in reader:
            if None in obj or None in obj.values():
                yield (
                    f"行 {reader.line_num}",
                    ("该行列数与表头不同", json.dumps(obj, ensure_ascii=False)),
                )
            else:
                yield f"行 {reader.line_num}", obj
    else:
        # 文件开头的编号约定和标定门限适用于后续的对应记录。
        lines = text.splitlines()
        if (
            lines
            and re.match(r"^(采样点编号从|噪声标定门限\s*[:=])", normalize(lines[0]))
            and len(lines) > 1
        ):
            for pos, body in paragraphs("\n" + "\n".join(lines[1:])):
                yield "行 1 + " + pos, lines[0] + "\n" + body
        else:
            yield from paragraphs(text)


def extract(source, pos, obj):
    row = {"来源": source, "位置": pos, "字段": {}, "依据": {}, "问题": []}
    if isinstance(obj, tuple):
        row["原文"] = obj[1]
        warn(row, obj[0])
        return row
    if isinstance(obj, str):
        row["原文"] = obj
        free_text(row, obj)
    else:
        row["原文"] = json.dumps(obj, ensure_ascii=False, indent=2)
        if isinstance(obj.get("plan"), dict) and isinstance(obj.get("file"), dict):
            plan = obj["plan"]
            structured(row, obj["file"])
            structured(
                row,
                {
                    "fs": plan.get("sampleRate"),
                    "blockMs": plan.get("blockMs"),
                    "duration_s": plan.get("seconds"),
                    "total_samples": plan.get("totalSamples"),
                    "family": plan.get("link"),
                },
            )
        else:
            structured(row, obj)
    f = row["字段"]
    if f.get("标注") and f.get("预测标签") and f["标注"] != f["预测标签"]:
        warn(row, "标注和预测不同，已分列")
    if f.get("标注") == "纯噪声" and f.get("信号状态") == "带噪":
        warn(row, "纯噪声与带噪信号描述同时出现")
    if f.get("IQ文件") is None and "IQ文件" in row["依据"]:
        warn(row, "同一段包含多个文件，请分段后重新提取")
    if "起点" in f:
        for end in ("终点(不含)", "终点(含)"):
            if f.get(end) is None or f["起点"] is None:
                continue
            try:
                if int(f["起点"]) >= int(f[end]) + int(end == "终点(含)"):
                    warn(row, "采样区间异常")
            except (ValueError, TypeError):
                warn(row, "请检查采样序号")
    if all(isinstance(f.get(k),int) and f[k]>0 for k in ("块数","块长(点)","总点数")):
        if f["块数"]*f["块长(点)"]!=f["总点数"]:
            warn(row,"块数与块长的乘积不等于总点数，请核对是否存在尾块、重叠或缺失")
    return row


def collect(paths, root):
    rows = []
    for path in paths:
        source = path.relative_to(root).as_posix()
        try:
            items = list(records(read_text(path), path.suffix.lower()))
            if not items:
                items = [("文件", ("文件为空或缺少记录", ""))]
            for pos, obj in items:
                rows.append(extract(source, pos, obj))
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            rows.append(extract(source, "文件", ("读取异常：" + str(exc), "详见源文件")))
    return rows


def cell(x):
    if isinstance(x, list):
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, str) and (
        x.lstrip().startswith(("=", "+", "-", "@")) or re.fullmatch(r"0\d+|\d{16,}", x)
    ):
        return "'" + x
    return x


def export(rows, folder):
    clean = []
    for r in rows:
        if any(v is not None for v in r["字段"].values()):
            clean.append(
                {"来源": r["来源"], "位置": r["位置"], **r["字段"], "提示": "；".join(r["问题"])}
            )
    used = {key for r in clean for key in r}
    headers = [k for k in PREFERRED if k in used] + sorted(
        used - set(PREFERRED) - {"来源", "位置", "提示"}
    )
    headers += ["来源", "位置", "提示"]
    with (folder / "关键信息.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        for row in clean:
            writer.writerow({k: cell(v) for k, v in row.items()})
    with (folder / "关键信息.jsonl").open("w", encoding="utf8") as stream:
        for row in clean:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    template = (BASE / "对照页模板.html").read_text(encoding="utf-8-sig")
    embedded = json.dumps(rows, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (folder / "原文对照.html").write_text(template.replace("__RECORDS__", embedded), encoding="utf8")
    print(f"输入 {len(rows)} 条，提取 {len(clean)} 条，有提示 {sum(bool(r['问题']) for r in rows)} 条。")
    return sum(any("异常" in msg for msg in r["问题"]) for r in rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, nargs="?", help="单个文本文件或文件夹")
    ap.add_argument("--demo", action="store_true", help="读取项目内选定的九份资料")
    ap.add_argument("--open", action="store_true", help="完成后打开本地对照页")
    args = ap.parse_args()
    results = BASE / "清洗结果"
    if args.demo:
        paths = [PROJECT / name for name in DEMO]
        root = PROJECT
    else:
        source = (args.input or BASE / "待清洗").resolve()
        root = source if source.is_dir() else source.parent
        candidates = sorted(source.rglob("*")) if source.is_dir() else [source]
        paths = [
            p
            for p in candidates
            if p.is_file() and p.suffix.lower() in EXTENSIONS and not p.is_relative_to(results)
        ]
        if not paths:
            ap.error("请把 TXT、JSON、JSONL、CSV、TSV、MD 或 LOG 文件放到“待清洗”，也可指定输入路径。")
    rows = collect(paths, root)
    results.mkdir(exist_ok=True)
    name = ("项目实测_" if args.demo else "文本提取_") + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest = results / name
    with tempfile.TemporaryDirectory(dir=results) as tmp:
        build = Path(tmp) / "output"
        build.mkdir()
        errors = export(rows, build)
        build.rename(dest)
    print(dest)
    if args.open and sys.platform == "win32":
        os.startfile(dest / "原文对照.html")
    if errors:
        print("部分记录存在异常，详见对照页的提示。")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""为带真值的演示结果生成可离线翻页的原时轴清洗图，核对保留的实际 IQ。"""
import argparse
import base64
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt, font_manager
from matplotlib.ticker import MaxNLocator, FormatStrFormatter
import numpy as np
from scipy.io import loadmat

COLORS = {"ordinary": "#D5EBF8", "high_value": "#BAE9D8", "noise": "#E3E5EA", "review": "#FFE2A3"}
NAMES = {"ordinary": "普通", "high_value": "高价值", "noise": "噪声", "review": "复核"}
DARK = "#18334E"


def read_outputs(folder, report):
    iq = loadmat(folder / "input_demo.mat", variable_names=["iq"])["iq"].ravel()
    kept = {}
    end = 0
    for row in report["frames"]:
        start, stop = row["start_sample"], row["stop_sample"]
        if start != end or stop <= start:
            raise ValueError("判决记录的原始采样区间有误")
        end = stop
        if row["predicted_label"] == "noise":
            if row["retained_file"] is not None:
                raise ValueError("噪声帧出现保留文件记录")
            continue
        data = loadmat(folder / row["retained_file"])
        segment = data["iq"].ravel()
        if (data["original_frame"].item() != row["frame"] or data["original_start_sample"].item() != start
                or data["original_stop_sample"].item() != stop or not np.array_equal(segment, iq[start:stop])):
            raise ValueError(f"第 {row['frame']} 帧导出与原始采样不一致")
        kept[row["frame"]] = segment
    actual = {file.relative_to(folder).as_posix() for file in (folder / "cleaned_frames").glob("*.mat")}
    expected = {r["retained_file"] for r in report["frames"] if r["retained_file"]}
    if end != iq.size or actual != expected:
        raise ValueError("文件数或采样覆盖范围不一致")
    return iq, kept


def tracks(axes, segment, start, fs):
    # 每个时间桶绘制最小值到最大值，保留正负幅值范围。
    bins = np.linspace(0, segment.size, min(80, segment.size)+1, dtype=int)
    t = (start+bins) * 1000/fs
    for ax, values, color in zip(axes, (segment.real, segment.imag), ("#2465A7", "#188679")):
        low = np.minimum.reduceat(values, bins[:-1])
        high = np.maximum.reduceat(values, bins[:-1])
        ax.fill_between(t, np.r_[low, low[-1]], np.r_[high, high[-1]], step="post",
                        color=color, linewidth=0, alpha=0.9)


def page(rows, report, iq, kept, ylim):
    fs = report["sample_rate_hz"]
    fig, axes = plt.subplots(5, 1, figsize=(13, 7.3), sharex=True,
                             gridspec_kw={"height_ratios": [1, 1, 0.65, 1, 1]})
    fig.subplots_adjust(left=.085, right=.986, top=.83, bottom=.15, hspace=.46)
    fig.text(.085, .955, "IQ 清洗前后对照", fontsize=21, weight="bold", color=DARK)
    fig.text(.085, .90, f"原始帧 {rows[0]['frame']}–{rows[-1]['frame']}  /  共 {len(report['frames'])} 帧"
             "      ·      上方为原始输入，下方为逐文件读回的保留片段", fontsize=12, color=DARK)
    for ax, label in zip(axes, ("输入 I", "输入 Q", "判决", "保留 I", "保留 Q")):
        ax.set_ylabel(label, rotation=0, ha="right", va="center", color=DARK, labelpad=8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#BAC7D3")
        if ax != axes[2]:
            ax.set_ylim(-ylim, ylim)
            ax.set_yticks([-ylim, 0, ylim])
            ax.axhline(0, color="#CCD6DF", linewidth=.6)
        ax.tick_params(labelsize=8, length=2)
    axes[2].set(yticks=[], ylim=(0, 1))
    for row in rows:
        start, stop = row["start_sample"], row["stop_sample"]
        left, right = np.array([start, stop])*1000/fs
        label = row["predicted_label"]
        tracks(axes[:2], iq[start:stop], start, fs)
        axes[2].axvspan(left, right, color=COLORS[label], ec="white")
        axes[2].text((left+right)/2, .5, f"{row['frame']} · {NAMES[label]}", ha="center", va="center",
                     color=DARK, fontsize=9)
        if row["frame"] in kept:
            tracks(axes[3:], kept[row["frame"]], start, fs)
        else:
            for ax in axes[3:]:
                ax.axvspan(left, right, facecolor=COLORS["noise"], zorder=2)
                ax.text((left+right)/2, 0, "剔除", ha="center", va="center", fontsize=8, color="#536174")
        for ax in [*axes[:2], *axes[3:]]:
            ax.axvline(left, linewidth=.55, color="#9EAEBE")
    axes[-1].set_xlim(rows[0]["start_sample"]*1000/fs, rows[-1]["stop_sample"]*1000/fs)
    axes[-1].xaxis.set_major_locator(MaxNLocator(8))
    axes[-1].xaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    axes[-1].set_xlabel("原始采样时间（ms）")
    fig.text(.085, .038, "I、Q 各轨显示时间桶内的最小至最大采样幅值。灰色空档保留原始时长，待复核帧保留全部采样。",
             fontsize=10, color="#45596B")
    output = io.BytesIO()
    fig.savefig(output, format="png", dpi=120)
    plt.close(fig)
    return output.getvalue()


def main(folder):
    report = json.loads((folder/"results.json").read_text(encoding="utf-8"))
    if report["source"]["kind"] != "demo":
        raise ValueError("本工具读取本轮仿真保存的 input_demo.mat")
    font = Path("C:/Windows/Fonts/msyh.ttc")
    if font.is_file():
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()
    iq, kept = read_outputs(folder, report)
    ylim = int(np.ceil(max(np.abs(iq.real).max(), np.abs(iq.imag).max())))
    frames = report["frames"]
    images = []
    for offset in range(0, len(frames), 12):
        png = page(frames[offset:offset+12], report, iq, kept, ylim)
        if offset == 0:
            (folder/"figures"/"04_清洗前后_原始时轴.png").write_bytes(png)
        images.append(base64.b64encode(png).decode("ascii"))
    html = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>逐帧清洗对照</title>
<style>body{margin:1rem auto;max-width:1300px;font:16px 'Microsoft YaHei',sans-serif;color:#18334e}
nav{display:flex;align-items:center;justify-content:center;gap:1rem;flex-wrap:wrap}
button{font:inherit;padding:.32rem .9rem}img{width:100%;display:block}input{width:min(34vw,350px)}</style>
<nav><button id="prev">上一页</button><label>选择页 <input id="seek" type="range" min="1" value="1"></label>
<output id="count"></output><button id="next">下一页</button></nav><img id="figure" alt="原始 IQ 与保留 IQ 对照">
<script>const pages=__PAGES__; const el=id=>document.getElementById(id);
const seek=el('seek');seek.max=pages.length;
function show(n){n=Math.max(1,Math.min(pages.length,n));seek.value=n;
el('figure').src='data:image/png;base64,'+pages[n-1];el('count').textContent=n+' / '+pages.length;
el('prev').disabled=n===1;el('next').disabled=n===pages.length}
seek.oninput=()=>show(+seek.value);el('prev').onclick=()=>show(+seek.value-1);
el('next').onclick=()=>show(+seek.value+1);show(1)</script></html>"""
    (folder/"清洗结果浏览.html").write_text(html.replace("__PAGES__", json.dumps(images)), encoding="utf-8")
    print(f"已核对 {len(kept)} 个保留文件，生成 {len(images)} 页清洗对照图")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    main(parser.parse_args().folder)


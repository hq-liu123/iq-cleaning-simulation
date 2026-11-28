"""从载频标签清洗的结果文件生成诊断图。"""

import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator


LABELS = {
    "ordinary": ("普通信号", "#17608C", "o"),
    "high_value": ("高价值信号", "#137C72", "D"),
    "noise": ("噪声", "#59697D", "x"),
    "review": ("待复核", "#966621", "^"),
}


def _numbers(frames, key):
    return np.array([np.nan if row[key] is None else row[key] for row in frames], dtype=float)


def _style(axis):
    axis.spines[["top", "right"]].set_visible(False)
    axis.set_axisbelow(True)
    axis.grid(axis="y", color="#D9E1EA", linewidth=0.7)


def _decisions(report, destination):
    frames = report["frames"]
    if not frames:
        raise ValueError("判决结果缺少帧记录")
    numbers = _numbers(frames, "frame")
    scores = _numbers(frames, "score")
    orders = _numbers(frames, "sorted_order")
    carriers_mhz = _numbers(frames, "carrier_hz") / 1e6
    labels = np.array([row["predicted_label"] for row in frames])
    has_score = np.isfinite(scores)
    has_carrier = np.isfinite(carriers_mhz)
    upper_threshold = float(report["threshold"])
    lower_threshold = float(report["noise_threshold"])

    figure = plt.figure(figsize=(10, 7.2), layout="constrained")
    grid = figure.add_gridspec(3, 1, height_ratios=[3.2, 2.8, 0.58])
    score_axis = figure.add_subplot(grid[0])
    carrier_axis = figure.add_subplot(grid[1])
    unknown_axis = figure.add_subplot(grid[2], sharex=carrier_axis)

    for key, (name, color, marker) in LABELS.items():
        match = labels == key
        if not match.any():
            continue
        score_axis.scatter(numbers[match & has_score], scores[match & has_score],
                           s=30, color=color, marker=marker, label=name, zorder=3)
        carrier_axis.scatter(orders[match & has_carrier], carriers_mhz[match & has_carrier],
                             s=30, color=color, marker=marker, zorder=3)
        unknown_axis.scatter(orders[match & ~has_carrier], np.zeros((match & ~has_carrier).sum()),
                              s=28, color=color, marker=marker, zorder=3)

    score_axis.axhline(upper_threshold, color="#A73D30", linestyle="--",
                       label=f"信号门限 {upper_threshold:.3g}")
    score_axis.axhline(lower_threshold, color="#7C5A26", linestyle=":",
                       label=f"噪声门限 {lower_threshold:.3g}")
    wide_scores = has_score.any() and np.max(scores[has_score]) > 20 * max(upper_threshold, 1.0)
    if wide_scores:
        score_axis.set_yscale("symlog", linthresh=max(upper_threshold, 1.0))
    score_axis.set_title("各帧得分与标定门限", loc="left", color="#183B60")
    score_axis.set_ylabel("检测得分（混合对数轴）" if wide_scores else "检测得分")
    score_axis.set_xlabel("原始帧编号")
    if (~has_score).any():
        score_axis.set_title(f"未评分 {int((~has_score).sum())} 帧", loc="right", color="#59697D", fontsize=10)
    score_axis.legend(loc="lower right", bbox_to_anchor=(1, 1.02), ncols=3,
                      frameon=False, fontsize=9)
    score_axis.margins(y=0.22)
    score_axis.set_xlim(numbers.min() - 0.6, numbers.max() + 0.6)
    score_axis.xaxis.set_major_locator(MaxNLocator(integer=True))

    carrier_axis.set_title("载频排序后的帧位置", loc="left", color="#183B60")
    carrier_axis.set_ylabel("估计载频（MHz）")
    carrier_axis.tick_params(axis="x", labelbottom=False)
    if not has_carrier.any():
        carrier_axis.set_ylim(-1, 1)
        carrier_axis.set_yticks([])
    unknown_axis.set_xlim(orders.min() - 0.6, orders.max() + 0.6)
    unknown_axis.set_ylim(-0.5, 0.5)
    unknown_axis.set_yticks([0], ["载频未定位"])
    unknown_axis.set_xlabel("排序后的位置")
    unknown_axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    for axis in (score_axis, carrier_axis, unknown_axis):
        _style(axis)
    figure.savefig(destination, dpi=165, facecolor="white")
    plt.close(figure)


def _bin_edges(centers):
    midpoints = (centers[:-1] + centers[1:]) / 2
    return np.r_[2 * centers[0] - midpoints[0], midpoints, 2 * centers[-1] - midpoints[-1]]


def _spectrum(source, destination):
    with np.load(source) as data:
        frequency_mhz = data["frequency_hz"] / 1e6
        cycle_mhz = data["cycle_hz"] / 1e6
        magnitude = data["magnitude"].astype(float)
    zero = np.flatnonzero(cycle_mhz == 0)
    if (magnitude.shape != (cycle_mhz.size, frequency_mhz.size) or zero.size != 1
            or min(frequency_mhz.size, cycle_mhz.size) < 2):
        raise ValueError("循环谱坐标与矩阵尺寸不匹配，或缺少唯一的零循环频率行")

    f_edges = _bin_edges(frequency_mhz)
    cycle_edges = _bin_edges(cycle_mhz)
    relative = magnitude / max(float(magnitude.max()), np.finfo(float).tiny)
    relative_db = np.ma.array(10 * np.log10(np.maximum(relative, 1e-8)), mask=magnitude <= 0)
    psd = magnitude[zero[0]]
    psd_db = 10 * np.log10(np.maximum(psd / max(float(psd.max()), np.finfo(float).tiny), 1e-8))
    carrier = frequency_mhz[np.argmax(psd)]

    figure = plt.figure(figsize=(10, 7.2), layout="constrained")
    grid = figure.add_gridspec(2, 2, height_ratios=[2.5, 1.25], width_ratios=[18, 0.6])
    image_axis = figure.add_subplot(grid[0, 0])
    power_axis = figure.add_subplot(grid[1, 0], sharex=image_axis)
    color_axis = figure.add_subplot(grid[0, 1])
    mesh = image_axis.pcolormesh(f_edges, cycle_edges, relative_db, vmin=-45, vmax=0, cmap="viridis",
                                 shading="flat", rasterized=True)
    figure.colorbar(mesh, cax=color_axis, label="相对循环谱幅值（dB）")
    image_axis.set_title("示例帧的循环谱 · 载频附近", loc="left", color="#183B60")
    image_axis.set_ylabel("循环频率 α（MHz）")
    image_axis.tick_params(axis="x", labelbottom=False)
    image_axis.set_ylim(max(cycle_edges[0], -8), min(cycle_edges[-1], 8))

    power_axis.plot(frequency_mhz, psd_db, color="#17608C", linewidth=1)
    power_axis.axvline(carrier, color="#A73D30", linestyle="--", linewidth=1.2,
                        label=f"峰值频率 {carrier:.3f} MHz")
    power_axis.set_title("α = 0 的功率谱截面", loc="left", color="#183B60")
    power_axis.set_xlabel("普通频率 f（MHz）")
    power_axis.set_ylabel("相对功率（dB）")
    power_axis.set_xlim(max(f_edges[0], carrier - 6), min(f_edges[-1], carrier + 6))
    power_axis.set_ylim(-80, 5)
    power_axis.legend(frameon=False, loc="lower left")
    _style(power_axis)
    figure.savefig(destination, dpi=165, facecolor="white")
    plt.close(figure)


def build_figures(run_dir: Path) -> list[str]:
    """返回逐帧决策图和可用的循环谱图的绝对路径。"""
    folder = Path(run_dir).resolve()
    report = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    output = folder / "figures"
    output.mkdir(exist_ok=True)
    font = Path("C:/Windows/Fonts/msyh.ttc")
    if font.is_file():
        font_manager.fontManager.addfont(font)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()

    decisions = output / "01_逐帧判决与载频排序.png"
    _decisions(report, decisions)
    paths = [str(decisions)]
    source = folder / "frequency_examples.npz"
    if source.is_file():
        spectrum = output / "02_循环谱与载频定位.png"
        _spectrum(source, spectrum)
        paths.append(str(spectrum))
    return paths

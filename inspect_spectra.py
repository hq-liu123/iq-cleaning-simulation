"""重绘选定原始帧的循环谱和功率谱，统一以各帧全频带平均功率谱密度为基准。"""

import argparse
import json
from pathlib import Path

import numpy as np

from plot_results import LABELS, _bin_edges, _style, font_manager, plt
from run_plan import MatIQ, make_spectrum, measure


def load_examples(run_dir, numbers, iq_key):
    report = json.loads((run_dir / "results.json").read_text(encoding="utf-8-sig"))
    settings = json.loads((run_dir / "config.json").read_text(encoding="utf-8-sig"))["conversion"]
    rows = {row["frame"]: row for row in report["frames"]}
    for number in numbers:
        if number not in rows:
            raise ValueError(f"结果中没有第 {number} 帧")
    source = report["source"]
    demo = source["kind"] == "demo"
    path = run_dir / "input_demo.mat" if demo else Path(source["input"])
    key = iq_key or ("iq" if demo else source.get("iq_key", "iq"))
    spectrum = make_spectrum(settings)
    examples = []
    with MatIQ(path, float(settings["sample_rate_hz"]), key) as reader:
        if reader.length != report["input_samples"]:
            raise ValueError("原始 MAT 的采样点数与结果记录不一致")
        for number in numbers:
            row = rows[number]
            start, stop = row["start_sample"], row["stop_sample"]
            if stop - start != int(settings["segment_samples"]):
                raise ValueError(f"第 {number} 帧不完整，无法沿用本次循环谱配置")
            iq = reader.read(start, stop)
            if not np.any(iq):
                raise ValueError(f"第 {number} 帧为全零帧，无法使用相对功率标尺")
            features = measure(spectrum, iq)
            examples.append((row, features))
    return examples


def draw(examples, focus_mhz, output):
    font = Path("C:/Windows/Fonts/msyh.ttc")
    if font.is_file():
        font_manager.fontManager.addfont(font)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font).get_name()

    first = examples[0][1]
    frequency = first["frequency_hz"] / 1e6
    cycles = first["cycle_hz"] / 1e6
    zero = np.flatnonzero(cycles == 0).item()
    f_edges = _bin_edges(frequency)
    cycle_edges = _bin_edges(cycles)
    xlim = (f_edges[0], f_edges[-1]) if focus_mhz is None else (focus_mhz - 6, focus_mhz + 6)
    if xlim[1] <= f_edges[0] or xlim[0] >= f_edges[-1]:
        raise ValueError("指定频带与计算出的频率范围不相交")

    # PSD 和 SCF 使用同一个全频带平均 PSD 作分母，即使图只显示局部频带。
    relative_db = []
    for _, features in examples:
        magnitude = features["magnitude"]
        mean_psd = np.mean(magnitude[zero], dtype=np.float64)
        relative_db.append(10 * np.log10(np.maximum(magnitude / mean_psd, 1e-12)))
    lower = -30
    upper = max(10, 5 * np.ceil(max(float(db.max()) for db in relative_db) / 5))

    figure, axes = plt.subplots(len(examples), 2, figsize=(12, 3.05 * len(examples) + 1.0),
                                sharex=True, squeeze=False, layout="constrained")
    figure.suptitle("原始帧循环谱与功率谱对照", fontsize=17, color="#183B60")
    for (row, features), db, (scf_axis, psd_axis) in zip(examples, relative_db, axes):
        label = LABELS[row["predicted_label"]][0]
        score = row["score"]
        description = f"第 {row['frame']} 帧 · {label} · 得分 {score:.3f}" if score is not None else f"第 {row['frame']} 帧 · {label}"
        masked = np.ma.masked_where(features["magnitude"][zero:] <= 0, db[zero:])
        mesh = scf_axis.pcolormesh(f_edges, cycle_edges[zero:], masked, cmap="viridis", vmin=lower,
                                    vmax=upper, shading="flat", rasterized=True)
        scf_axis.set_title(description + " · 循环谱", loc="left", color="#183B60")
        scf_axis.set_ylim(0, min(8, cycle_edges[-1]))
        scf_axis.set_ylabel("循环频率 α（MHz）")
        scf_axis.spines[["top", "right"]].set_visible(False)

        psd_axis.plot(frequency, db[zero], color="#17608C", linewidth=1)
        carrier = row["carrier_hz"]
        if carrier is not None and xlim[0] <= carrier / 1e6 <= xlim[1]:
            psd_axis.axvline(carrier / 1e6, linestyle="--", color="#A73D30",
                             label=f"载频偏移 {carrier / 1e6:.3f} MHz")
            psd_axis.legend(frameon=False, loc="lower left")
        psd_axis.set_title("α = 0 的功率谱截面", loc="left", color="#183B60")
        psd_axis.set_ylabel("相对平均 PSD（dB）")
        psd_axis.set_ylim(lower, upper)
        psd_axis.set_xlim(*xlim)
        _style(psd_axis)

    for axis in axes[-1]:
        axis.set_xlabel("基带频率偏移 f（MHz）")
    figure.colorbar(mesh, ax=axes[:, 0].tolist(), label="相对平均 PSD（dB）", shrink=0.94, pad=0.02)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=165, facecolor="white")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    parser.add_argument("--frames", nargs="+", type=int, default=[1, 2, 9], help="原始帧号，默认 1 2 9")
    parser.add_argument("--focus-mhz", type=float, help="基带中心频率偏移，统一显示该点 ±6 MHz")
    parser.add_argument("--iq-key", help="原始 MAT 使用非默认 IQ 变量名时指定")
    parser.add_argument("--output", type=Path, help="新建的 PNG 路径")
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    output = (args.output or run_dir / "figures" / "03_循环谱逐帧对照.png").resolve()
    if output.suffix.lower() != ".png" or output.exists():
        parser.error("输出必须是尚不存在的 PNG 路径")
    if args.focus_mhz is not None and not np.isfinite(args.focus_mhz):
        parser.error("--focus-mhz 必须是有限频率")
    try:
        draw(load_examples(run_dir, args.frames, args.iq_key), args.focus_mhz, output)
    except (OSError, KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(f"输出图片 {output}")


if __name__ == "__main__":
    main()

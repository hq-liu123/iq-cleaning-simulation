"""按方案.docx处理复数IQ，并保存载频排序和清洗结果。"""

import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path

import numpy as np
from scipy.io import savemat

from demo_data import build_demo, gaussian_noise
from frequency_features import measure
from plot_results import build_figures


HERE = Path(__file__).resolve().parent
from mat_io import MatIQ, digest, read_mat_fields

LABELS = {"ordinary": "普通信号", "high_value": "高价值信号", "noise": "噪声", "review": "待复核"}
DEMO_SEED = 20261125
DEMO_NOISE_FRAMES = 200


def make_spectrum(conversion):
    method = conversion.get("method")
    if method == "symmetric_acp":
        from 循环谱算法 import ACPSpectrum
        return ACPSpectrum(conversion)
    raise ValueError(f"未知循环谱方法：{method}")


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_settings(path):
    settings = json.loads(path.read_text(encoding="utf-8-sig"))
    fs = float(settings["conversion"]["sample_rate_hz"])
    bands = sorted(settings["carrier_bands_hz"], key=lambda item: item["min_hz"])
    if {band["label"] for band in bands} != {"ordinary", "high_value"}:
        raise ValueError("载频配置必须提供普通信号和高价值信号的频段")
    stop = -math.inf
    for band in bands:
        start, end = band["min_hz"], band["max_hz"]
        if not -fs / 2 <= start < end < fs / 2 or start <= stop:
            raise ValueError("载频配置必须在有符号的采样频带内，且频段不能重叠")
        stop = end
    if not 0 < settings["signal_tail_fraction"] < settings["noise_tail_fraction"] < 1:
        raise ValueError("门限尾部比例应满足 0 < signal_tail_fraction < noise_tail_fraction < 1")
    return settings


def read_iq(path, fs, frame_samples, key):
    fields = read_mat_fields(path, ("frame_samples",))
    if "frame_samples" in fields:
        field = fields["frame_samples"]
        if field.size != 1 or field.item() != frame_samples:
            raise ValueError(f"{path.name} 的 frame_samples 与配置不一致")
    with MatIQ(path, fs, key) as source:
        return source.read(0, source.length)


def calibrate_noise(spectrum, reference, settings):
    n = int(settings["conversion"]["segment_samples"])
    if reference.size % n or reference.size // n < 100:
        raise ValueError("纯噪声参考至少需要 100 帧完整 IQ")
    scores = []
    for frame in reference.reshape(-1, n):
        if not np.any(frame):
            raise ValueError("纯噪声标定不能使用全零帧")
        scores.append(measure(spectrum, frame)["score"])
    ordered = np.sort(scores)
    signal_tail = math.floor(len(scores) * settings["signal_tail_fraction"])
    noise_tail = math.floor(len(scores) * settings["noise_tail_fraction"])
    return float(ordered[-noise_tail - 1]), float(ordered[-signal_tail - 1]), scores


def analyze_frames(iq, spectrum, settings, noise_threshold, signal_threshold, truth=None, expected_carriers=None):
    n = int(settings["conversion"]["segment_samples"])
    rows, example, first_example = [], None, None
    for frame_number, start in enumerate(range(0, iq.size, n), 1):
        stop = min(start + n, iq.size)
        segment = iq[start:stop]
        row = {"frame": frame_number, "start_sample": start, "stop_sample": stop,
               "predicted_label": "review", "carrier_hz": None, "score": None,
               "peak_to_mean": None, "cycle_to_mean": None, "reason": "partial_or_zero",
               "truth_label": truth[frame_number - 1] if truth is not None else None,
               "expected_carrier_hz": expected_carriers[frame_number - 1] if expected_carriers is not None else None}
        if segment.size == n and np.any(segment):
            features = measure(spectrum, segment)
            if first_example is None:
                first_example = {name: features[name] for name in ("frequency_hz", "cycle_hz", "magnitude")}
            for key in ("score", "peak_to_mean", "cycle_to_mean"):
                row[key] = features[key]
            if row["score"] <= noise_threshold:
                row.update(predicted_label="noise", reason="noise_reference_range")
            elif row["score"] <= signal_threshold:
                row["reason"] = "between_thresholds"
            else:
                carrier = features["carrier_hz"]
                row.update(carrier_hz=carrier, reason="carrier_outside_bands")
                for band in settings["carrier_bands_hz"]:
                    if band["min_hz"] <= carrier <= band["max_hz"]:
                        row.update(predicted_label=band["label"], reason="carrier_in_configured_band")
                        break
                if example is None:
                    example = {name: features[name] for name in ("frequency_hz", "cycle_hz", "magnitude")}
        row["label_zh"] = LABELS[row["predicted_label"]]
        rows.append(row)
    return rows, example if example is not None else first_example


def arrange(rows):
    ordered = sorted(rows, key=lambda row: (
        row["carrier_hz"] is None, row["carrier_hz"] or 0.0, row["frame"]
    ))
    ordered_offset = kept_order = 0
    for order, row in enumerate(ordered, 1):
        points = row["stop_sample"] - row["start_sample"]
        row.update(sorted_order=order, sorted_start_sample=ordered_offset,
                   sorted_stop_sample=ordered_offset + points, cleaned_order=None,
                   retained_file=None)
        ordered_offset += points
        if row["predicted_label"] != "noise":
            kept_order += 1
            row.update(cleaned_order=kept_order, retained_file=f"cleaned_frames/frame_{row['frame']:06d}.mat")
    return ordered, [row for row in ordered if row["predicted_label"] != "noise"]


def write_sorted_record(path, iq, rows, fs, n):
    joined = np.concatenate([iq[row["start_sample"]:row["stop_sample"]] for row in rows])
    savemat(path, {
        "iq": joined.reshape(-1, 1), "sample_rate_hz": fs, "frame_samples": n,
        "original_frame": np.array([row["frame"] for row in rows], dtype=np.int64),
        "original_start_sample": np.array([row["start_sample"] for row in rows], dtype=np.int64),
        "original_stop_sample": np.array([row["stop_sample"] for row in rows], dtype=np.int64),
        "output_start_sample": np.array([row["sorted_start_sample"] for row in rows], dtype=np.int64),
        "output_stop_sample": np.array([row["sorted_stop_sample"] for row in rows], dtype=np.int64),
    })
    return int(joined.size)


def write_retained_frames(output, iq, rows, fs, n):
    (output / "cleaned_frames").mkdir()
    total = 0
    for row in rows:
        start, stop = row["start_sample"], row["stop_sample"]
        iq_frame = iq[start:stop]
        savemat(output / row["retained_file"], {
            "iq": iq_frame.reshape(-1, 1), "sample_rate_hz": fs, "frame_samples": n,
            "original_frame": row["frame"], "original_start_sample": start, "original_stop_sample": stop,
        })
        total += iq_frame.size
    return total


def write_index(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def evaluate(rows):
    metrics = {}
    for label in ("ordinary", "high_value", "noise"):
        matching = [row for row in rows if row["truth_label"] == label]
        metrics[label] = {"total": len(matching),
                          "correct_label": sum(row["predicted_label"] == label for row in matching),
                          "removed": sum(row["predicted_label"] == "noise" for row in matching)}
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true", help="使用可复现的三类仿真 IQ")
    mode.add_argument("--input", type=Path, help="实际待处理 MAT 文件")
    parser.add_argument("--noise-reference", type=Path, help="独立确认的纯噪声 MAT 文件")
    parser.add_argument("--config", type=Path, help="载频范围和循环谱配置 JSON")
    parser.add_argument("--iq-key", default="iq", help="输入和标定文件的 IQ 变量名")
    parser.add_argument("--snr-db", type=float, default=10, help="仿真信噪比")
    parser.add_argument("--frames-per-class", type=int, default=12, help="演示中每个真实类别的测试帧数")
    parser.add_argument("--calibration-frames", type=int, default=DEMO_NOISE_FRAMES, help="演示中独立纯噪声标定帧数")
    parser.add_argument("--seed", type=int, default=DEMO_SEED, help="演示测试集的随机种子")
    parser.add_argument("--output", type=Path, help="新的输出目录")
    args = parser.parse_args()
    if args.input and (args.noise_reference is None or args.config is None):
        parser.error("--input 需要同时指定 --noise-reference 和 --config")
    if args.demo and (args.noise_reference is not None or not math.isfinite(args.snr_db)):
        parser.error("--demo 使用独立生成的标定数据且要求有效的 --snr-db")
    if args.demo and (args.frames_per_class < 1 or args.calibration_frames < 100 or args.seed < 0):
        parser.error("仿真每类至少 1 帧，标定至少 100 帧，随机种子必须非负")
    config_path = args.config or HERE / "ACP仿真配置.json"
    settings = read_settings(config_path)
    conversion = settings["conversion"]
    fs, n = float(conversion["sample_rate_hz"]), int(conversion["segment_samples"])
    output = (args.output or HERE / "结果" / datetime.now().strftime("%Y%m%d_%H%M%S")).resolve()
    if output.exists():
        parser.error(f"结果目录已存在：{output}")

    truth = expected_carriers = None
    if args.demo:
        frames, truth, expected_carriers = build_demo(fs, n, args.snr_db, args.seed, args.frames_per_class)
        iq = frames.reshape(-1)
        noise_rng = np.random.default_rng(args.seed + 1)
        noise = gaussian_noise(noise_rng, args.calibration_frames * n)
        sources = {"kind": "demo", "snr_db": args.snr_db, "test_seed": args.seed,
                   "calibration_seed": args.seed + 1, "frames_per_class": args.frames_per_class,
                   "calibration_frames": args.calibration_frames}
    else:
        input_path, noise_path = args.input.resolve(), args.noise_reference.resolve()
        input_hash, noise_hash = digest(input_path), digest(noise_path)
        if input_hash == noise_hash:
            raise ValueError("待清洗 IQ 与纯噪声标定不能使用同一个文件")
        iq = read_iq(input_path, fs, n, args.iq_key)
        noise = read_iq(noise_path, fs, n, args.iq_key)
        sources = {"kind": "input", "input": str(input_path), "input_sha256": input_hash,
                   "noise_reference": str(noise_path), "noise_reference_sha256": noise_hash}

    spectrum = make_spectrum(conversion)
    print(f"标定 {noise.size // n} 帧独立纯噪声", flush=True)
    noise_threshold, signal_threshold, calibration_scores = calibrate_noise(spectrum, noise, settings)
    print(f"提取频率特征并贴标签，共 {(iq.size + n - 1) // n} 帧", flush=True)
    rows, example = analyze_frames(iq, spectrum, settings, noise_threshold, signal_threshold, truth, expected_carriers)
    ordered, kept = arrange(rows)

    output.mkdir(parents=True, exist_ok=False)
    if args.demo:
        savemat(output / "input_demo.mat", {"iq": iq.reshape(-1, 1), "sample_rate_hz": fs, "frame_samples": n})
    sorted_samples = write_sorted_record(output / "carrier_sorted_iq.mat", iq, ordered, fs, n)
    cleaned_samples = write_retained_frames(output, iq, kept, fs, n)
    fields = list(rows[0])
    write_index(output / "frame_labels.csv", rows, fields)
    write_index(output / "carrier_order.csv", ordered, fields)
    write_index(output / "retained_index.csv", kept, fields)
    if example is not None:
        np.savez_compressed(output / "frequency_examples.npz", **example)
    write_json(output / "config.json", settings)
    counts = {label: sum(row["predicted_label"] == label for row in rows) for label in LABELS}
    result = {"sample_rate_hz": fs, "frame_samples": n, "source": sources,
              "carrier_reference": "complex baseband frequency offset in Hz",
              "noise_threshold": noise_threshold, "threshold": signal_threshold,
              "calibration_scores": calibration_scores, "counts": counts,
              "input_samples": int(iq.size), "sorted_samples": sorted_samples, "cleaned_samples": cleaned_samples,
              "evaluation": evaluate(rows) if truth is not None else None,
              "sample_index_convention": "zero-based half-open [start_sample, stop_sample)",
              "frames": rows}
    write_json(output / "results.json", result)
    result["figures"] = build_figures(output)
    write_json(output / "results.json", result)
    print("标签计数", {LABELS[key]: value for key, value in counts.items()}, flush=True)
    print(f"输出目录 {output}", flush=True)


if __name__ == "__main__":
    main()

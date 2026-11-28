"""为载频标签清洗构造独立的、带真值的合成 IQ 帧。"""

from numbers import Integral

import numpy as np


ORDINARY_CARRIERS_HZ = (15_625_000.0, 23_437_500.0)
HIGH_VALUE_CARRIERS_HZ = (62_500_000.0, 78_125_000.0)
ORDINARY_MODULATION_HZ = 976_562.5
HIGH_VALUE_MODULATION_HZ = 1_953_125.0


def gaussian_noise(rng, samples):
    """生成独立同分布的复高斯白噪声，期望复功率为 1。"""
    real = rng.standard_normal(samples)
    imag = rng.standard_normal(samples)
    return ((real + 1j * imag) / np.sqrt(2)).astype(np.complex64)


def build_demo(sample_rate_hz, frame_samples, snr_db, seed, frames_per_class=12):
    """返回 3 × frames_per_class 个交错复数帧，以及类别和载频真值。"""
    highest_component_hz = max(HIGH_VALUE_CARRIERS_HZ) + 2 * HIGH_VALUE_MODULATION_HZ
    if not np.isfinite(sample_rate_hz) or sample_rate_hz <= 2 * highest_component_hz:
        raise ValueError("采样率必须容纳合成信号的载波与调制边带")
    if frame_samples < 1 or not np.isfinite(snr_db):
        raise ValueError("帧长必须为正，SNR 必须是有限数值")
    if isinstance(frames_per_class, bool) or not isinstance(frames_per_class, Integral) or frames_per_class < 1:
        raise ValueError("每类帧数必须为正整数")

    rng = np.random.default_rng(seed)
    time = np.arange(frame_samples) / sample_rate_hz
    signal_rms = 10.0 ** (snr_db / 20.0)
    frames, truth_labels, true_carriers_hz = [], [], []

    for repetition in range(frames_per_class):
        for label in rng.permutation(("ordinary", "high_value", "noise")):
            noise = gaussian_noise(rng, frame_samples)
            carrier_hz = None
            if label == "ordinary":
                carrier_hz = ORDINARY_CARRIERS_HZ[repetition % 2]
                angle = 2 * np.pi * ORDINARY_MODULATION_HZ * time + rng.uniform(0, 2 * np.pi)
                envelope = 1.0 + 0.35 * np.cos(angle)
            elif label == "high_value":
                carrier_hz = HIGH_VALUE_CARRIERS_HZ[repetition % 2]
                angle = 2 * np.pi * HIGH_VALUE_MODULATION_HZ * time + rng.uniform(0, 2 * np.pi)
                envelope = 1.0 + 0.50 * np.cos(angle) + 0.20 * np.cos(2 * angle)

            if carrier_hz is None:
                frame = noise
            else:
                carrier_angle = 2 * np.pi * carrier_hz * time + rng.uniform(0, 2 * np.pi)
                clean_signal = envelope * np.exp(1j * carrier_angle)
                clean_signal *= signal_rms / np.sqrt(np.mean(np.abs(clean_signal) ** 2))
                frame = (clean_signal + noise).astype(np.complex64)

            frames.append(frame)
            truth_labels.append(str(label))
            true_carriers_hz.append(carrier_hz)

    return np.stack(frames), truth_labels, true_carriers_hz

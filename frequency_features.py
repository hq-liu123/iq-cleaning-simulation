"""Measure the dominant frequency and cyclic structure of one complete IQ frame."""

import numpy as np


def measure(spectrum, iq):
    """Estimate frequency relative to the tuning center and dimensionless evidence scores."""
    magnitude, info = spectrum.estimate(iq)
    frequency_hz = np.asarray(info["frequency_hz"])
    cycle_hz = np.asarray(info["cycle_hz"])

    zero_row = np.flatnonzero(cycle_hz == 0).item()
    psd = magnitude[zero_row]
    peak = int(np.argmax(psd))
    mean_psd = float(np.mean(psd, dtype=np.float64))
    if mean_psd <= 0:
        raise ValueError("零循环频率行的平均功率必须大于 0")

    # Exclude near-zero cycle frequencies and the redundant negative-cycle rows.
    minimum_cycle = 3 * float(info["native_cycle_step_hz"])
    cyclic_region = info["valid"] & (cycle_hz[:, None] >= minimum_cycle)
    peak_to_mean = float(psd[peak]) / mean_psd
    cycle_to_mean = float(np.max(magnitude, where=cyclic_region, initial=0)) / mean_psd
    return {
        "carrier_hz": float(frequency_hz[peak]),
        "peak_to_mean": peak_to_mean,
        "cycle_to_mean": cycle_to_mean,
        "score": max(peak_to_mean, cycle_to_mean),
        "magnitude": magnitude,
        "frequency_hz": frequency_hz,
        "cycle_hz": cycle_hz,
    }

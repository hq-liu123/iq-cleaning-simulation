"""对复数 IQ 计算对称平均循环周期图（ACP）。依赖 NumPy，可单独导入。
方法参照 CycloTorch 的 CSC_ACP / cpsd。estimate 返回幅值矩阵和坐标。
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


class ACPSpectrum:
    def __init__(self, settings):
        self.fs = float(settings["sample_rate_hz"])
        self.n = int(settings["segment_samples"])
        self.length = int(settings["window_samples"])
        self.hop = int(settings["hop_samples"])
        self.positive = np.asarray(settings["positive_cycle_hz"], dtype=float)
        if not (np.isfinite(self.fs) and self.fs > 0 and 2 <= self.length <= self.n
                and 0 < self.hop <= self.length and (self.n - self.length) % self.hop == 0):
            raise ValueError("采样率必须为正，每帧须可按配置完整分窗")
        if (self.positive.ndim != 1 or not self.positive.size or not np.all(np.isfinite(self.positive))
                or self.positive[0] <= 0 or self.positive[-1] >= self.fs
                or np.any(np.diff(self.positive) <= 0)):
            raise ValueError("正循环频率须在 (0, Fs) 内严格递增")
        self.frequency = np.fft.fftshift(np.fft.fftfreq(self.length, d=1/self.fs))
        self.cycles = np.r_[-self.positive[::-1], 0., self.positive]
        self.valid = np.abs(self.frequency)[None, :] + np.abs(self.cycles[:, None])/2 <= self.fs/2
        self.window = np.hanning(self.length + 1)[:-1]
        self.scale = self.fs * np.sum(self.window**2)
        time = np.arange(self.n) / self.fs
        self.shifts = np.exp(1j * np.pi * self.positive[:, None] * time)

    def _fft_windows(self, x):
        windows = sliding_window_view(x, self.length)[::self.hop]
        return np.fft.fft(windows * self.window, axis=1)

    def estimate(self, iq):
        x = np.asarray(iq)
        if x.shape != (self.n,) or not np.all(np.isfinite(x)):
            raise ValueError("输入须为单帧、有限的一维采样序列")
        zero = self.positive.size
        magnitude = np.empty((len(self.cycles), self.length))
        fft = self._fft_windows(x)
        magnitude[zero] = np.fft.fftshift(np.mean(np.abs(fft)**2, axis=0)) / self.scale
        for i, shift in enumerate(self.shifts, 1):
            upper = self._fft_windows(x * shift.conj())
            lower = self._fft_windows(x * shift)
            cross = np.mean(upper * lower.conj(), axis=0) / self.scale
            row = np.abs(np.fft.fftshift(cross))
            magnitude[zero+i] = row
            magnitude[zero-i] = row  # 同一输入的自循环谱对 ±α 呈共轭对称
        magnitude[~self.valid] = 0
        return magnitude, {"frequency_hz": self.frequency, "cycle_hz": self.cycles,
                           "valid": self.valid, "native_cycle_step_hz": self.fs/self.n}


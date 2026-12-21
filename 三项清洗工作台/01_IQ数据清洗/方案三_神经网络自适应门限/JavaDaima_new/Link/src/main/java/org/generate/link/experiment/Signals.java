package org.generate.link.experiment;

/**
 * 波形合成的公共小工具：相位折叠与 RMS 定标。
 *
 * <p>各链路都是“先写满复基带，再整段定标”的顺序，所以功率口径只需要一份实现：
 * 信号段按实测能量缩放到 E|s|² = amplitude²，全零段（保护间隔、块间隔）保持为零。</p>
 */
final class Signals {

    static final double TWO_PI = 2.0 * Math.PI;

    private Signals() {
    }

    /** 把相位折回 [0, 2π)。 */
    static double wrap(double phase) {
        if (phase >= TWO_PI) {
            return phase - TWO_PI;
        }
        if (phase < 0.0) {
            return phase + TWO_PI;
        }
        return phase;
    }

    /** 把 [offset, offset + length) 的复信号缩放到 E|s|² = amplitude²；全零段保持不变。 */
    static void scaleToRms(double[] real, double[] imaginary, int offset, int length, double amplitude) {
        double sum = 0.0;
        for (int i = 0; i < length; i++) {
            sum += real[offset + i] * real[offset + i] + imaginary[offset + i] * imaginary[offset + i];
        }
        if (sum <= 0.0) {
            return;
        }
        double scale = amplitude / Math.sqrt(sum / length);
        for (int i = 0; i < length; i++) {
            real[offset + i] *= scale;
            imaginary[offset + i] *= scale;
        }
    }
}

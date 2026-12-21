package org.generate.link.experiment;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

/** 校验 Link 11 的 16 音并行 DQPSK 波形：前导双音、数据帧 16 音、电平与相位翻转。 */
class Link11WaveformTest {

    private static final int SAMPLE_RATE = 48_000;
    private static final int FRAME_SAMPLES = 640; // 13.333 ms @ 48 kHz
    private static final Map<String, Object> OPTIONS = Map.of(
            "frameRate", Link11.RATE_FAST,
            "messageFrames", "2",
            "addressFrames", 2,
            "gapMs", 0.0);

    @Test
    void preambleCarriesOnlyDopplerAndSyncTones() {
        Signal signal = render();
        double doppler = magnitude(signal, 0, FRAME_SAMPLES, 605.0);
        double sync = magnitude(signal, 0, FRAME_SAMPLES, 2_915.0);
        double dataTone = magnitude(signal, 0, FRAME_SAMPLES, 935.0);

        assertThat(doppler).isGreaterThan(0.0);
        // 前导：605 Hz 为 +12 dB，2915 Hz 为 +6 dB，故幅度比为 2。
        assertThat(sync).isCloseTo(doppler / 2.0, within(doppler * 0.05));
        assertThat(dataTone).isLessThan(sync * 0.05);
    }

    @Test
    void syncToneFlipsByHalfCycleAtEveryPreambleFrame() {
        Signal signal = render();
        double angle = 2.0 * Math.PI * 2_915.0 / SAMPLE_RATE;
        double expected = angle * FRAME_SAMPLES + Math.PI;
        double first = phase(signal, 0, FRAME_SAMPLES, 2_915.0);
        double second = phase(signal, FRAME_SAMPLES, FRAME_SAMPLES, 2_915.0);
        assertThat(Math.cos(second - first - expected)).isCloseTo(1.0, within(0.15));
    }

    @Test
    void phaseReferenceAndDataFramesCarryAllSixteenTones() {
        Signal signal = render();
        int reference = 5 * FRAME_SAMPLES;
        int data = 8 * FRAME_SAMPLES; // 5 前导 + 1 相位参考 + 2 起始；地址在停止码之后

        assertThat(magnitude(signal, reference, FRAME_SAMPLES, 605.0)).isGreaterThan(0.0);
        for (int tone = 1; tone < Link11.TONE_COUNT; tone++) {
            double toneMagnitude = magnitude(signal, reference, FRAME_SAMPLES, Link11.toneHz(tone));
            assertThat(toneMagnitude).as("相位参考帧 %s Hz", Link11.toneHz(tone)).isGreaterThan(0.0);
            assertThat(magnitude(signal, data, FRAME_SAMPLES, Link11.toneHz(tone)))
                    .as("数据帧 %s Hz", Link11.toneHz(tone)).isGreaterThan(0.0);
        }

        double doppler = magnitude(signal, data, FRAME_SAMPLES, 605.0);
        double dataTone = magnitude(signal, data, FRAME_SAMPLES, 935.0);
        assertThat(dataTone).isCloseTo(doppler / 2.0, within(doppler * 0.1));
    }

    @Test
    void blockRmsMatchesRequestedSignalAmplitude() {
        Signal signal = render();
        double power = 0.0;
        for (int i = 0; i < signal.real().length; i++) {
            power += signal.real()[i] * signal.real()[i] + signal.imaginary()[i] * signal.imaginary()[i];
        }
        double rms = Math.sqrt(power / signal.real().length);
        assertThat(rms).isCloseTo(1.0, within(0.05));
    }

    private static Signal render() {
        Link11 link = new Link11();
        PlanResponse plan = link.plan(new PlanRequest(SAMPLE_RATE, 2_000.0, OPTIONS));
        assertThat(plan.valid()).isTrue();
        int blockSamples = (int) (plan.totalSamples() / plan.blocks());
        double[] real = new double[blockSamples];
        double[] imaginary = new double[blockSamples];
        String payload = "011010011100001011110000101001010110100011110000";
        link.renderer(plan, OPTIONS, 42L, new int[]{1}, payload, null)
                .render(real, imaginary, 0, 0, 1.0);
        return new Signal(real, imaginary);
    }

    /** 用单频复相关估计一段窗口内的幅度（Hann 窗抑制相邻音泄漏）。 */
    private static double magnitude(Signal signal, int from, int samples, double frequency) {
        double[] correlation = correlate(signal, from, samples, frequency);
        return Math.hypot(correlation[0], correlation[1]) / windowGain(samples);
    }

    private static double phase(Signal signal, int from, int samples, double frequency) {
        double[] correlation = correlate(signal, from, samples, frequency);
        return Math.atan2(correlation[1], correlation[0]);
    }

    private static double[] correlate(Signal signal, int from, int samples, double frequency) {
        double omega = 2.0 * Math.PI * frequency / SAMPLE_RATE;
        double sumReal = 0.0;
        double sumImaginary = 0.0;
        for (int i = 0; i < samples; i++) {
            double window = 0.5 - 0.5 * Math.cos(2.0 * Math.PI * i / (samples - 1));
            double cosine = Math.cos(omega * i);
            double sine = Math.sin(omega * i);
            double real = signal.real()[from + i];
            double imaginary = signal.imaginary()[from + i];
            sumReal += window * (real * cosine + imaginary * sine);
            sumImaginary += window * (imaginary * cosine - real * sine);
        }
        return new double[]{sumReal, sumImaginary};
    }

    private static double windowGain(int samples) {
        double gain = 0.0;
        for (int i = 0; i < samples; i++) {
            gain += 0.5 - 0.5 * Math.cos(2.0 * Math.PI * i / (samples - 1));
        }
        return gain;
    }

    private record Signal(double[] real, double[] imaginary) {
    }
}

package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.PlanResponse.Segment;
import org.generate.link.repo.StorageInfo;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;

/**
 * Link4A 合成 2FSK V/R 实验：一次突发 = V 突发 + 等待 + R 突发 + 块尾。
 *
 * <p>V/R 只是“前向突发 / 应答突发”的界面标签；时长、比特速率、频点均为虚构通用参数，
 * 与任何真实链路、同步、帧结构或射频参数无关。</p>
 */
@Component
public class Link4A extends LinkProfile {

    public static final String CODE = "link4a";
    public static final String NAME = "Link4A";
    public static final String EXPERIMENT_NAME = "link4a-synthetic-2fsk";

    /** 突发时长与合成周期（虚构，单位 ms）。 */
    public static final int V_MS = 12;
    public static final int R_MS = 9;
    public static final int PERIOD_MS = 30;
    public static final int MAX_WAIT_MS = PERIOD_MS - V_MS - R_MS; // 9

    /** 比特速率（虚构）：每比特采样点数 = 采样率 / 比特速率。 */
    public static final int BIT_RATE = 2_000;
    public static final int V_BITS = V_MS * BIT_RATE / 1000; // 24
    public static final int R_BITS = R_MS * BIT_RATE / 1000; // 18

    /** 2FSK 的两个虚构频点。 */
    public static final double TONE_BIT0_HZ = 3_000.0;
    public static final double TONE_BIT1_HZ = 7_000.0;

    /** 采样率可调范围：2000 Hz 的整数倍。 */
    public static final int DEFAULT_SAMPLE_RATE = 48_000;
    public static final int SAMPLE_RATE_STEP = 2_000;
    public static final int MIN_SAMPLE_RATE = 16_000;
    public static final int MAX_SAMPLE_RATE = 192_000;

    /** 界面上默认的等待时长（ms）。 */
    public static final double DEFAULT_WAIT_MS = 3.5;

    private static final long DOMAIN_V_PAYLOAD = 0x4004L;
    private static final long DOMAIN_R_PAYLOAD = 0x5005L;

    @Override
    public String code() {
        return CODE;
    }

    @Override
    public int order() {
        return 10;
    }

    @Override
    public String name() {
        return NAME;
    }

    @Override
    public String experimentName() {
        return EXPERIMENT_NAME;
    }

    @Override
    public List<PayloadField> payloadFields(Map<String, Object> options) {
        return List.of(PayloadField.v("V 载荷", V_BITS), PayloadField.r("R 载荷", R_BITS));
    }

    @Override
    public ConfigResponse config(StorageInfo storage) {
        return config(storage,
                ConfigFactory.sampleRateNumber(DEFAULT_SAMPLE_RATE, MIN_SAMPLE_RATE, MAX_SAMPLE_RATE,
                        SAMPLE_RATE_STEP,
                        SAMPLE_RATE_STEP + " Hz 整数倍，" + MIN_SAMPLE_RATE + "–" + MAX_SAMPLE_RATE + " Hz"),
                ConfigFactory.durationSeconds(0.6, PERIOD_MS / 1000.0,
                        "一块 = 30 ms（V 12 + 间隔 + R 9 + 块尾）；按整块取整，最少 2 块"),
                List.of(FieldSpec.number("waitMs", "V–R 间隔", "ms",
                        "0–" + MAX_WAIT_MS + " ms，按采样点取整", DEFAULT_WAIT_MS, 0, MAX_WAIT_MS, 0.5)),
                payloadFields(Map.of()));
    }

    @Override
    protected PlanResponse planValid(PlanRequest request) {
        double waitMs = Options.number(request.options(), "waitMs", DEFAULT_WAIT_MS);
        Layout layout = layout(request.sampleRate());
        if (!Double.isFinite(waitMs) || waitMs < 0 || waitMs > MAX_WAIT_MS) {
            throw new IllegalArgumentException("V–R 间隔需在 0–" + MAX_WAIT_MS + " ms 之间（当前 " + waitMs + "）");
        }
        int blocks = blockCount(request.durationMs(), layout.blockMs());

        int fs = layout.sampleRate();
        int waitSamples = waitSamples(waitMs, layout);
        int tail = layout.tailSamples(waitSamples);
        List<Segment> segments = PlanResponse.withPeriod(List.of(
                Segment.of("V 突发", layout.vSamples(), fs),
                Segment.of("V–R 间隔", waitSamples, fs),
                Segment.of("R 突发", layout.rSamples(), fs),
                Segment.of("块尾", tail, fs)), fs, layout.periodSamples());
        return PlanResponse.of(CODE, fs, request.durationMs(), layout.periodSamples(), blocks, segments,
                payloadFields(request.options()));
    }

    @Override
    public Renderer renderer(PlanResponse plan, Map<String, Object> options, long fileSeed,
                             int[] labels, String payloadV, String payloadR) {
        Layout layout = layout(plan.sampleRate());
        int waitSamples = waitSamples(Options.number(options, "waitMs", DEFAULT_WAIT_MS), layout);
        boolean manual = payloadV != null && payloadR != null;
        String[] vPayloads = blockPayloads(labels, fileSeed, DOMAIN_V_PAYLOAD, V_BITS,
                manual ? payloadV : null);
        String[] rPayloads = blockPayloads(labels, fileSeed, DOMAIN_R_PAYLOAD, R_BITS,
                manual ? payloadR : null);

        return (real, imaginary, offset, blockIndex, amplitude) -> {
            String v = vPayloads[blockIndex];
            if (v == null) {
                return;
            }
            // 复基带 |s|² = peak²（cos²+sin²），因此峰值直接取 amplitude 就得到目标 RMS。
            double peak = amplitude;
            int cursor = renderBurst(real, imaginary, offset, v, layout, peak);
            renderBurst(real, imaginary, cursor + waitSamples, rPayloads[blockIndex], layout, peak);
        };
    }

    /** 连续相位 2FSK 突发，比特内按采样率累加相位，跨比特保持连续；返回结束位置。 */
    private static int renderBurst(double[] real, double[] imaginary, int offset, String bits,
                                   Layout layout, double peak) {
        double phase = 0.0;
        double twoPi = 2.0 * Math.PI;
        int cursor = offset;
        for (int bit = 0; bit < bits.length(); bit++) {
            double frequency = bits.charAt(bit) == '1' ? TONE_BIT1_HZ : TONE_BIT0_HZ;
            double step = twoPi * frequency / layout.sampleRate();
            for (int s = 0; s < layout.samplesPerBit(); s++) {
                real[cursor] = peak * Math.cos(phase);
                imaginary[cursor] = peak * Math.sin(phase);
                phase += step;
                if (phase > twoPi) {
                    phase -= twoPi;
                }
                cursor++;
            }
        }
        return cursor;
    }

    private static int waitSamples(double waitMs, Layout layout) {
        return Math.max(0, Math.min(layout.maxWaitSamples(),
                (int) Math.round(waitMs * layout.samplesPerMs())));
    }

    /** 某个采样率下的采样点布局。 */
    public record Layout(int sampleRate, int samplesPerMs, int samplesPerBit,
                         int vSamples, int rSamples, int periodSamples) {

        public int maxWaitSamples() {
            return MAX_WAIT_MS * samplesPerMs;
        }

        public int tailSamples(int waitSamples) {
            return periodSamples - vSamples - waitSamples - rSamples;
        }

        public double blockMs() {
            return PlanResponse.ms(periodSamples, sampleRate);
        }
    }

    /** 校验采样率并推算各段采样点；非法采样率抛 IllegalArgumentException，消息可直接展示。 */
    public static Layout layout(int sampleRate) {
        if (sampleRate < MIN_SAMPLE_RATE || sampleRate > MAX_SAMPLE_RATE
                || sampleRate % SAMPLE_RATE_STEP != 0) {
            throw new IllegalArgumentException("采样率需为 " + SAMPLE_RATE_STEP + " Hz 的整数倍，范围 "
                    + MIN_SAMPLE_RATE + "–" + MAX_SAMPLE_RATE + " Hz（当前 " + sampleRate + " Hz）");
        }
        int samplesPerMs = sampleRate / 1000;
        return new Layout(sampleRate, samplesPerMs, sampleRate / BIT_RATE,
                V_MS * samplesPerMs, R_MS * samplesPerMs, PERIOD_MS * samplesPerMs);
    }
}

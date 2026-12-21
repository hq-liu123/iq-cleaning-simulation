package org.generate.link.experiment;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.junit.jupiter.api.Test;

import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class StarlinkTest {

    private static final int FS = 240_000_000;
    private static final Map<String, Object> BASE = Map.of("constellation", "4qam", "cfoHz", 0.0);
    private static final Starlink LINK = new Starlink();

    @Test
    void frameGeometryMatchesThePublishedFrame() {
        assertThat(Starlink.SLOT_SAMPLES).isEqualTo(1056);
        assertThat(Starlink.SLOTS_PER_FRAME * Starlink.SLOT_SAMPLES + Starlink.GUARD_SAMPLES)
                .isEqualTo(320_000);
        assertThat(Starlink.ACTIVE_SAMPLES).isEqualTo(318_912);
        assertThat(Starlink.SAMPLE_RATE / Starlink.FFT_SIZE).isEqualTo(234_375);

        Starlink.Layout layout = Starlink.layout(FS);
        assertThat(layout.frameMs()).isEqualTo(1.3333);
        assertThat(layout.blockMs()).isCloseTo(4.0 / 3.0, within(1e-9));
    }

    @Test
    void planDescribesOneFramePerBlock() {
        PlanResponse plan = LINK.plan(new PlanRequest(FS, 4 * 4.0 / 3.0, BASE));
        assertThat(plan.valid()).isTrue();
        assertThat(plan.blocks()).isEqualTo(4);
        assertThat(plan.blockMs()).isEqualTo(1.3333);
        assertThat(plan.totalSamples()).isEqualTo(4L * 320_000);
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("PSS", "SSS", "控制头（推测）", "业务区", "CM1SS", "CSS",
                        "保护间隔", "信号周期");
        long sum = plan.segments().stream().limit(7).mapToLong(PlanResponse.Segment::samples).sum();
        assertThat(sum).isEqualTo(320_000);
        assertThat(plan.payloadFields()).isEmpty();
    }

    @Test
    void pssKeepsThePublishedPolarityAndRepetition() {
        Frame frame = render(BASE, 7L, 1.0);
        // 整帧按有效区 RMS 定标，所以 PSS 的绝对幅度带一个全局系数；结构检查只看相对关系。
        double magnitude = Math.hypot(frame.real[0], frame.imaginary[0]);
        for (int i = 0; i < Starlink.SLOT_SAMPLES; i++) {
            assertThat(Math.hypot(frame.real[i], frame.imaginary[i]))
                    .as("PSS 第 %d 点应为等幅", i).isCloseTo(magnitude, within(1e-9));
        }
        for (int i = 0; i < Starlink.CYCLIC_PREFIX; i++) {
            assertThat(frame.real[i]).as("前缀与末段反号：%d", i)
                    .isCloseTo(-frame.real[1024 + i], within(1e-9));
            assertThat(frame.imaginary[i]).isCloseTo(-frame.imaginary[1024 + i], within(1e-9));
        }
        for (int i = 0; i < 128; i++) {
            assertThat(frame.real[160 + i]).as("主段反号：%d", i)
                    .isCloseTo(-frame.real[32 + i], within(1e-9));
        }
        for (int copy = 1; copy < 7; copy++) {
            for (int i = 0; i < 128; i++) {
                assertThat(frame.real[160 + copy * 128 + i]).as("第 %d 次重复", copy)
                        .isCloseTo(frame.real[160 + i], within(1e-9));
            }
        }
        // 论文给出的前 8 个相位前缀：u = exp(jπ(0.25 + [0,1,2,1,0,1,0,1]/2))，主段取反号。
        int[] prefix = {0, 1, 2, 1, 0, 1, 0, 1};
        for (int i = 0; i < prefix.length; i++) {
            double expected = Math.PI * (0.25 + prefix[i] / 2.0) + Math.PI;
            double actual = Math.atan2(frame.imaginary[32 + i], frame.real[32 + i]);
            assertThat(Math.cos(actual - expected)).as("u[%d] 的相位", i)
                    .isCloseTo(1.0, within(1e-9));
        }
    }

    @Test
    void sssFillsOnlyThePublishedSubcarriers() {
        Frame frame = render(BASE, 7L, 1.0);
        BigInteger code = new BigInteger(Starlink.SSS_HEX.replaceAll("\\s+", ""), 16);

        for (int bin : new int[]{0, 1, 1022, 1023}) {
            double[] value = bin(frame, 1088, bin);
            assertThat(Math.hypot(value[0], value[1])).as("空载波 %d", bin).isLessThan(1e-9);
        }
        // 系数按 √1020 / 1024 还原后整体带一个定标系数，所以用第一个非零子载波归一化再比相位。
        double[] reference = bin(frame, 1088, Starlink.FIRST_ACTIVE_BIN);
        double scale = Math.hypot(reference[0], reference[1]);
        assertThat(scale).isGreaterThan(0.0);
        for (int bin = Starlink.FIRST_ACTIVE_BIN;
             bin < Starlink.FIRST_ACTIVE_BIN + Starlink.ACTIVE_BINS; bin++) {
            int index = bin - Starlink.FIRST_ACTIVE_BIN;
            int phase = code.shiftRight(2 * index).and(BigInteger.valueOf(3)).intValue();
            double expectedRe = switch (phase) {
                case 0 -> 1.0;
                case 2 -> -1.0;
                default -> 0.0;
            };
            double expectedIm = switch (phase) {
                case 1 -> 1.0;
                case 3 -> -1.0;
                default -> 0.0;
            };
            double[] value = bin(frame, 1088, bin);
            assertThat(value[0] / scale).as("子载波 %d 实部", bin)
                    .isCloseTo(expectedRe, within(1e-9));
            assertThat(value[1] / scale).as("子载波 %d 虚部", bin)
                    .isCloseTo(expectedIm, within(1e-9));
        }
    }

    @Test
    void idleBlocksStaySilentAndTheGuardIntervalIsZero() {
        double[] real = new double[Starlink.FRAME_SAMPLES];
        double[] imaginary = new double[Starlink.FRAME_SAMPLES];
        renderer(BASE, new int[]{0, 1}, 5L).render(real, imaginary, 0, 0, 1.0);
        assertThat(Arrays.stream(real).anyMatch(value -> value != 0.0))
                .as("labels=0 的块不写任何信号").isFalse();

        Frame frame = render(BASE, 7L, 1.0);
        for (int i = Starlink.ACTIVE_SAMPLES; i < Starlink.FRAME_SAMPLES; i++) {
            assertThat(frame.real[i]).as("保护间隔第 %d 点", i).isZero();
            assertThat(frame.imaginary[i]).isZero();
        }
    }

    @Test
    void frameRmsMatchesTheSnrAmplitudeForBothConstellations() {
        for (String constellation : List.of("4qam", "16qam")) {
            double amplitude = 2.0;
            Frame frame = render(Map.of("constellation", constellation, "cfoHz", 0.0), 11L, amplitude);
            double sum = 0.0;
            for (int i = 0; i < Starlink.ACTIVE_SAMPLES; i++) {
                sum += frame.real[i] * frame.real[i] + frame.imaginary[i] * frame.imaginary[i];
            }
            assertThat(Math.sqrt(sum / Starlink.ACTIVE_SAMPLES)).as(constellation)
                    .isCloseTo(amplitude, within(1e-9));
        }
    }

    @Test
    void constantCarrierOffsetRotatesTheWholeFrame() {
        double cfoHz = 40_000.0;
        Frame plain = render(BASE, 7L, 1.0);
        Frame shifted = render(Map.of("constellation", "4qam", "cfoHz", cfoHz), 7L, 1.0);
        for (int n : new int[]{0, 1, 17, 1055, 1056, 200_000, 319_999}) {
            double phase = 2.0 * Math.PI * cfoHz * n / FS;
            double expectedRe = plain.real[n] * Math.cos(phase) - plain.imaginary[n] * Math.sin(phase);
            double expectedIm = plain.real[n] * Math.sin(phase) + plain.imaginary[n] * Math.cos(phase);
            assertThat(shifted.real[n]).as("第 %d 点实部", n).isCloseTo(expectedRe, within(1e-9));
            assertThat(shifted.imaginary[n]).as("第 %d 点虚部", n).isCloseTo(expectedIm, within(1e-9));
        }
    }

    @Test
    void sampleRateIsFixedAndOptionsAreValidated() {
        PlanResponse wrongRate = LINK.plan(new PlanRequest(120_000_000, 5.3333, BASE));
        assertThat(wrongRate.valid()).isFalse();
        assertThat(wrongRate.message()).contains("240 MHz");

        PlanResponse badConstellation = LINK.plan(new PlanRequest(FS, 5.3333,
                Map.of("constellation", "8qam")));
        assertThat(badConstellation.valid()).isFalse();
        assertThat(badConstellation.message()).contains("4QAM");

        PlanResponse badCfo = LINK.plan(new PlanRequest(FS, 5.3333,
                Map.of("constellation", "4qam", "cfoHz", 120_000_000.0)));
        assertThat(badCfo.valid()).isFalse();
        assertThat(badCfo.message()).contains("载波频偏");
    }

    @Test
    void sameSeedReproducesTheFrameAndDifferentSeedsChangeOnlyThePayload() {
        Frame first = render(BASE, 7L, 1.0);
        Frame again = render(BASE, 7L, 1.0);
        assertThat(again.real).containsExactly(first.real);
        assertThat(again.imaginary).containsExactly(first.imaginary);

        Frame other = render(BASE, 8L, 1.0);
        // PSS/SSS/CSS 与种子无关；整帧定标系数随业务符号略有不同，所以比较相位而不是幅度。
        for (int i : new int[]{0, 5, 100, 500, 1055}) {
            assertThat(Math.atan2(other.imaginary[i], other.real[i]))
                    .as("PSS 第 %d 点与种子无关", i)
                    .isCloseTo(Math.atan2(first.imaginary[i], first.real[i]), within(1e-9));
        }
        int dataStart = Starlink.FIRST_DATA_SLOT * Starlink.SLOT_SAMPLES;
        assertThat(Arrays.copyOfRange(other.real, dataStart, dataStart + Starlink.SLOT_SAMPLES))
                .as("业务符号随种子变化")
                .isNotEqualTo(Arrays.copyOfRange(first.real, dataStart, dataStart + Starlink.SLOT_SAMPLES));
    }

    private static final class Frame {

        private final double[] real;
        private final double[] imaginary;

        private Frame(double[] real, double[] imaginary) {
            this.real = real;
            this.imaginary = imaginary;
        }
    }

    private static Frame render(Map<String, Object> options, long seed, double amplitude) {
        double[] real = new double[Starlink.FRAME_SAMPLES];
        double[] imaginary = new double[Starlink.FRAME_SAMPLES];
        renderer(options, new int[]{1, 0}, seed).render(real, imaginary, 0, 0, amplitude);
        return new Frame(real, imaginary);
    }

    private static LinkProfile.Renderer renderer(Map<String, Object> options, int[] labels, long seed) {
        PlanResponse plan = LINK.plan(new PlanRequest(FS, labels.length * 4.0 / 3.0, options));
        assertThat(plan.valid()).as(plan.message()).isTrue();
        return LINK.renderer(plan, options, seed, labels, null, null);
    }

    /** 单个子载波系数的参考 DFT：1024 点、从 {@code start} 起，按 √1020 / 1024 还原。 */
    private static double[] bin(Frame frame, int start, int bin) {
        double sumRe = 0.0;
        double sumIm = 0.0;
        for (int n = 0; n < Starlink.FFT_SIZE; n++) {
            double angle = -2.0 * Math.PI * bin * n / Starlink.FFT_SIZE;
            double cos = Math.cos(angle);
            double sin = Math.sin(angle);
            double re = frame.real[start + n];
            double im = frame.imaginary[start + n];
            sumRe += re * cos - im * sin;
            sumIm += re * sin + im * cos;
        }
        double norm = Math.sqrt(Starlink.ACTIVE_BINS) / Starlink.FFT_SIZE;
        return new double[]{sumRe * norm, sumIm * norm};
    }
}

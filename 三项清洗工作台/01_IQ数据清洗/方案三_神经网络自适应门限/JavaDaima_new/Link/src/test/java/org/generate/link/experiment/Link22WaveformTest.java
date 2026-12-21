package org.generate.link.experiment;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class Link22WaveformTest {

    private static final Map<String, Object> HF_4800 = Map.of("profile", "hf_ff", "rate", "4800");
    private static final Map<String, Object> UHF_FIXED =
            Map.of("profile", "uhf_ff", "hopping", "fixed");
    private static final Map<String, Object> UHF_HOP =
            Map.of("profile", "uhf_ff", "hopping", "hop");
    private static final Map<String, Object> L11 = Map.of("profile", "hf_l11");

    @Test
    void hfFrameIsThePublicMediaCodeFrame() {
        Link22.Layout layout = Link22.layout(24_000, HF_4800);
        assertThat(layout.blockSamples()).isEqualTo(2_700);       // 112.5 ms
        assertThat(layout.samplesPerSymbol()).isEqualTo(10);      // 2400 Bd
        assertThat(Link22.HF_FRAME_SYMBOLS).isEqualTo(270);
        assertThat(Link22.HF_SECTIONS * (Link22.HF_DATA_SYMBOLS + Link22.HF_PROBE_SYMBOLS))
                .isEqualTo(Link22.HF_FRAME_SYMBOLS);
        assertThat(layout.dataBits()).isEqualTo(177 * 3);
        assertThat(Link22.layout(48_000, HF_4800).blockSamples()).isEqualTo(5_400);
        assertThat(Link22.layout(12_000, HF_4800).blockSamples()).isEqualTo(1_350);
    }

    @Test
    void hfRateTiersKeepTheFrameAndChangeOnlyTheConstellation() {
        assertThat(Link22.layout(24_000, Map.of("profile", "hf_ff", "rate", "3200")).dataBits())
                .isEqualTo(354);
        assertThat(Link22.layout(24_000, Map.of("profile", "hf_ff", "rate", "4800")).dataBits())
                .isEqualTo(531);
        assertThat(Link22.layout(24_000, Map.of("profile", "hf_ff", "rate", "6400")).dataBits())
                .isEqualTo(708);
        assertThat(Link22.layout(24_000, Map.of("profile", "hf_ff", "rate", "9600")).dataBits())
                .isEqualTo(1_062);
        for (Map<String, Object> options : java.util.List.<Map<String, Object>>of(
                Map.of("profile", "hf_ff", "rate", "3200"),
                Map.of("profile", "hf_ff", "rate", "9600"))) {
            assertThat(Link22.layout(24_000, options).blockSamples()).isEqualTo(2_700);
        }
    }

    @Test
    void uhfFrameIs48msWithThePublicPacketSizes() {
        Link22.Layout fixed = Link22.layout(48_000, UHF_FIXED);
        assertThat(fixed.blockSamples()).isEqualTo(2_304);        // 48 ms
        assertThat(fixed.uhfDataSymbols()).isEqualTo(144);
        assertThat(Link22.UHF_FF_BITS).isEqualTo(608);
        assertThat(Link22.UHF_FF_BITS * 1000.0 / Link22.UHF_FRAME_MS)
                .isCloseTo(12_667, within(0.5));
        assertThat(Link22.UHF_GUARD_MS).isCloseTo(0.5, within(1e-9));

        Link22.Layout hopping = Link22.layout(48_000, UHF_HOP);
        assertThat(hopping.blockSamples()).isEqualTo(2_304);
        assertThat(hopping.uhfDataSymbols()).isEqualTo(116);
        assertThat(Link22.UHF_HOP_BITS).isEqualTo(464);
        assertThat(Link22.layout(96_000, UHF_FIXED).samplesPerSymbol()).isEqualTo(30);
        assertThat(Link22.layout(192_000, UHF_FIXED).blockSamples()).isEqualTo(9_216);
    }

    @Test
    void link11CompatibleProfileKeepsTheLink11FrameClock() {
        Link22.Layout layout = Link22.layout(12_000, L11);
        assertThat(layout.l11FrameSamples()).isEqualTo(160);      // 13.333 ms
        assertThat(layout.blockSamples()).isEqualTo(3_200);       // 20 帧
        assertThat(Link22.L11_FRAMES).isEqualTo(20);
        assertThat(Link22.L11_DATA_FRAMES).isEqualTo(12);
        assertThat(Link22.L11_BITS_PER_FRAME).isEqualTo(30);
        assertThat(Link22.PAYLOAD_BITS)
                .isEqualTo(Link22.L11_DATA_FRAMES * Link22.L11_DATA_BITS_PER_FRAME);
    }

    @Test
    void hfPlanExposesDataAndProbeSections() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(24_000, 112.5, HF_4800));
        assertThat(plan.valid()).isTrue();
        assertThat(plan.blockMs()).isEqualTo(112.5);
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("数据 1", "微探针 1", "数据 2", "微探针 2", "数据 3", "微探针 3", "信号周期");
        assertThat(plan.segments().get(0).samples()).isEqualTo(590);
        assertThat(plan.segments().get(1).samples()).isEqualTo(310);
    }

    @Test
    void renderedHfFrameFillsTheBlockAroundThe1800HzSubcarrier() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(24_000, 112.5, HF_4800));
        double[] real = new double[2_700];
        double[] imaginary = new double[2_700];
        link.renderer(plan, HF_4800, 20261130L, new int[]{1, 0}, null, null)
                .render(real, imaginary, 0, 0, 1.0);

        assertThat(rms(real, imaginary, 0, 2_700)).isCloseTo(1.0, within(1e-6));
        assertThat(meanFrequency(real, imaginary, 0, 2_700, 24_000))
                .isCloseTo(Link22.HF_SUBCARRIER_HZ, within(120.0));
        assertThat(Arrays.stream(real).allMatch(Double::isFinite)).isTrue();
    }

    @Test
    void renderedUhfFrameLeavesTheGuardSilent() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(48_000, 48.0, UHF_FIXED));
        double[] real = new double[2_304];
        double[] imaginary = new double[2_304];
        link.renderer(plan, UHF_FIXED, 7L, new int[]{1, 0}, null, null)
                .render(real, imaginary, 0, 0, 1.0);

        int guard = 2_304 - Link22.UHF_FRAME_SYMBOLS * 15;
        assertThat(guard).isEqualTo(24);
        for (int i = 2_304 - guard; i < 2_304; i++) {
            assertThat(real[i]).isZero();
            assertThat(imaginary[i]).isZero();
        }
        assertThat(rms(real, imaginary, 0, 2_304 - guard)).isCloseTo(1.0, within(1e-6));
        assertThat(Math.abs(meanFrequency(real, imaginary, 0, 2_304 - guard, 48_000)))
                .isLessThan(300.0);
    }

    @Test
    void uhfHopMovesTheFrameToAnotherFrequency() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(48_000, 96.0, UHF_HOP));
        assertThat(plan.valid()).isTrue();
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("跳频同步", "数据", "保护间隔", "信号周期");

        LinkProfile.Renderer renderer = link.renderer(plan, UHF_HOP, 2026L, new int[]{1, 1}, null, null);
        double[] real = new double[4_608];
        double[] imaginary = new double[4_608];
        renderer.render(real, imaginary, 0, 0, 1.0);
        renderer.render(real, imaginary, 2_304, 1, 1.0);

        double first = meanFrequency(real, imaginary, 0, 2_280, 48_000);
        double second = meanFrequency(real, imaginary, 2_304, 2_280, 48_000);
        double hopStep = Link22.UHF_HOP_STEP * 48_000;
        assertThat(Math.abs(first - second)).isGreaterThan(hopStep * 0.8);
        assertThat(Math.abs(first)).isLessThanOrEqualTo(0.26 * 48_000);
        assertThat(Math.abs(second)).isLessThanOrEqualTo(0.26 * 48_000);
    }

    @Test
    void link11ProfileRendersSixteenToneBurst() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(12_000, 266.6667, L11));
        assertThat(plan.valid()).isTrue();
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("前导", "相位参考", "数据", "停止", "信号周期");

        double[] real = new double[3_200];
        double[] imaginary = new double[3_200];
        link.renderer(plan, L11, 5L, new int[]{1, 0}, null, null)
                .render(real, imaginary, 0, 0, 1.0);

        assertThat(rms(real, imaginary, 0, 3_200)).isCloseTo(1.0, within(1e-6));
        double preamble = rms(real, imaginary, 0, 160);
        double data = rms(real, imaginary, 6 * 160, 160);
        assertThat(preamble).isGreaterThan(0.0);
        assertThat(data).isGreaterThan(0.0);
    }

    @Test
    void renderingIsRepeatableForTheSameSeed() {
        Link22 link = new Link22();
        PlanResponse plan = link.plan(new PlanRequest(96_000, 96.0, UHF_HOP));
        double[] first = new double[4_608];
        double[] firstImaginary = new double[4_608];
        double[] second = new double[4_608];
        double[] secondImaginary = new double[4_608];
        link.renderer(plan, UHF_HOP, 11L, new int[]{1, 1}, null, null)
                .render(first, firstImaginary, 0, 0, 2.0);
        link.renderer(plan, UHF_HOP, 11L, new int[]{1, 1}, null, null)
                .render(second, secondImaginary, 0, 0, 2.0);
        assertThat(second).containsExactly(first);
        assertThat(secondImaginary).containsExactly(firstImaginary);
    }

    private static double rms(double[] real, double[] imaginary, int offset, int length) {
        double sum = 0.0;
        for (int i = offset; i < offset + length; i++) {
            sum += real[i] * real[i] + imaginary[i] * imaginary[i];
        }
        return Math.sqrt(sum / length);
    }

    /** 平均瞬时频率（相邻样点相位差的平均），用来确认副载波与跳频位置。 */
    private static double meanFrequency(double[] real, double[] imaginary, int offset, int length,
                                        int sampleRate) {
        double sumReal = 0.0;
        double sumImaginary = 0.0;
        for (int i = offset; i < offset + length - 1; i++) {
            if ((real[i] == 0.0 && imaginary[i] == 0.0)
                    || (real[i + 1] == 0.0 && imaginary[i + 1] == 0.0)) {
                continue;
            }
            sumReal += real[i + 1] * real[i] + imaginary[i + 1] * imaginary[i];
            sumImaginary += imaginary[i + 1] * real[i] - real[i + 1] * imaginary[i];
        }
        return Math.atan2(sumImaginary, sumReal) / (2.0 * Math.PI) * sampleRate;
    }
}

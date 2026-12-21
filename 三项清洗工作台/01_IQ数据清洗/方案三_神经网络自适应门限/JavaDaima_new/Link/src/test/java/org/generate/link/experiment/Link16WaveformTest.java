package org.generate.link.experiment;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

class Link16WaveformTest {

    private static final int FS = 10_000_000;
    private static final Map<String, Object> STD_DP =
            Map.of("packing", "std_dp", "hopping", "hop", "jitter", "on");
    private static final Map<String, Object> P2DP =
            Map.of("packing", "p2dp", "hopping", "hop", "jitter", "on");

    @Test
    void stdDpUsesPublic258PulseTrain() {
        Link16.Layout layout = Link16.layout(FS, STD_DP);
        assertThat(layout.pulses()).isEqualTo(258);
        assertThat(layout.dataPulses()).isEqualTo(186);
        assertThat(layout.pulsesPerSymbol()).isEqualTo(2);
        assertThat(layout.dataSymbols()).isEqualTo(93);
        assertThat(layout.payloadBits()).isEqualTo(225);
        assertThat(layout.trainSamples()).isEqualTo(33_540);   // 258 × 13 µs
        assertThat(layout.blockSamples()).isEqualTo(78_125);   // 7.8125 ms
        assertThat(layout.guardSamples()).isEqualTo(18_530);   // 1.853 ms
        assertThat(layout.jitterMaxSamples()).isEqualTo(26_055);
        assertThat(layout.jitterMaxSamples() + layout.trainSamples() + layout.guardSamples())
                .isEqualTo(layout.blockSamples());
    }

    @Test
    void packedFormatsUse444PulseTrain() {
        Link16.Layout p2dp = Link16.layout(FS, P2DP);
        assertThat(p2dp.pulses()).isEqualTo(444);
        assertThat(p2dp.dataSymbols()).isEqualTo(186);
        assertThat(p2dp.trainSamples()).isEqualTo(57_720);     // 444 × 13 µs
        assertThat(p2dp.jitterMaxSamples()).isEqualTo(1_875);

        Link16.Layout p4sp = Link16.layout(FS, Map.of("packing", "p4sp"));
        assertThat(p4sp.pulses()).isEqualTo(444);
        assertThat(p4sp.dataPulses()).isEqualTo(372);
        assertThat(p4sp.payloadBits()).isEqualTo(900);

        Link16.Layout p2sp = Link16.layout(FS, Map.of("packing", "p2sp"));
        assertThat(p2sp.pulses()).isEqualTo(258);
        assertThat(p2sp.dataSymbols()).isEqualTo(186);
        assertThat(p2sp.payloadBits()).isEqualTo(450);
    }

    @Test
    void twentyMegahertzDoublesThePulseGrid() {
        Link16.Layout layout = Link16.layout(20_000_000, STD_DP);
        assertThat(layout.chipSamples()).isEqualTo(4);
        assertThat(layout.pulseSamples()).isEqualTo(128);
        assertThat(layout.periodSamples()).isEqualTo(260);
        assertThat(layout.blockSamples()).isEqualTo(156_250);
        assertThat(layout.trainSamples()).isEqualTo(67_080);
        assertThat(layout.jitterMaxSamples()).isEqualTo(52_110);
    }

    @Test
    void abstractChannelsKeepTheMainLobeInsideNyquist() {
        assertThat(Link16.channelCount(20_000_000)).isEqualTo(5);
        assertThat(Link16.channelCount(10_000_000)).isEqualTo(3);
        assertThat(Link16.channelOffsetHz(20_000_000, 0)).isEqualTo(-4_000_000.0);
        assertThat(Link16.channelOffsetHz(20_000_000, 2)).isEqualTo(0.0);
        assertThat(Link16.channelOffsetHz(20_000_000, 4)).isEqualTo(4_000_000.0);
        assertThat(Link16.channelOffsetHz(10_000_000, 0)).isEqualTo(-1_000_000.0);
        assertThat(Link16.channelOffsetHz(10_000_000, 1)).isEqualTo(0.0);
        assertThat(Link16.channelOffsetHz(10_000_000, 2)).isEqualTo(1_000_000.0);

        double mainLobeHz = 3_750_000.0;   // 5 Mcps 的 MSK 主瓣
        for (int fs : Link16.SAMPLE_RATES) {
            for (int channel = 0; channel < Link16.channelCount(fs); channel++) {
                assertThat(Math.abs(Link16.channelOffsetHz(fs, channel)) + mainLobeHz)
                        .as("%d Hz 第 %d 个频道不得越过奈奎斯特", fs, channel)
                        .isLessThanOrEqualTo(fs / 2.0);
                assertThat(Math.abs(Link16.channelOmega(fs, channel))).isLessThan(Math.PI);
            }
        }
    }

    @Test
    void ccskUsesThePublicStartingSequenceAndThirtyTwoShifts() {
        assertThat(Link16.codeword(0) ^ Link16.PN_CHIPS).isEqualTo(0x7CE90AECL);
        Set<Long> codewords = new HashSet<>();
        for (int symbol = 0; symbol < 32; symbol++) {
            codewords.add(Link16.codeword(symbol));
        }
        assertThat(codewords).hasSize(32);
    }

    @Test
    void renderedSlotKeepsJitterGuardAndPulseCount() {
        Link16 link = new Link16();
        PlanResponse plan = link.plan(new PlanRequest(FS, 7.8125, STD_DP));
        assertThat(plan.valid()).isTrue();

        double[] real = new double[78_125];
        double[] imaginary = new double[78_125];
        LinkProfile.Renderer renderer = link.renderer(plan, STD_DP, 20261130L, new int[]{1, 0}, null, null);
        renderer.render(real, imaginary, 0, 0, 1.0);

        Link16.Layout layout = Link16.layout(FS, STD_DP);
        int first = 0;
        while (first < real.length && real[first] == 0.0 && imaginary[first] == 0.0) {
            first++;
        }
        assertThat(first).isBetween(0, layout.jitterMaxSamples());

        int last = real.length - 1;
        while (last > 0 && real[last] == 0.0 && imaginary[last] == 0.0) {
            last--;
        }
        assertThat(last).isLessThan(first + layout.trainSamples());
        assertThat(last).isGreaterThan(first + layout.trainSamples() - layout.periodSamples());

        int runs = 0;
        boolean inside = false;
        for (int i = 0; i < real.length; i++) {
            boolean on = real[i] != 0.0 || imaginary[i] != 0.0;
            if (on && !inside) {
                runs++;
            }
            inside = on;
        }
        assertThat(runs).isEqualTo(258);

        double sum = 0.0;
        int period = layout.periodSamples();
        int pulseSamples = layout.pulseSamples();
        for (int pulse = 0; pulse < layout.pulses(); pulse++) {
            int start = first + pulse * period;
            for (int sample = 0; sample < pulseSamples; sample++) {
                sum += real[start + sample] * real[start + sample]
                        + imaginary[start + sample] * imaginary[start + sample];
            }
        }
        double rms = Math.sqrt(sum / ((double) layout.pulses() * pulseSamples));
        assertThat(rms).isCloseTo(1.0, within(1e-6));
    }

    @Test
    void jitterCanBeSwitchedOffAndRenderingIsRepeatable() {
        Link16 link = new Link16();
        Map<String, Object> still = Map.of("packing", "std_dp", "hopping", "hop", "jitter", "off");
        PlanResponse plan = link.plan(new PlanRequest(FS, 7.8125, still));

        double[] real = new double[78_125];
        double[] imaginary = new double[78_125];
        link.renderer(plan, still, 7L, new int[]{1, 0}, null, null).render(real, imaginary, 0, 0, 1.0);
        assertThat(real[0] != 0.0 || imaginary[0] != 0.0).isTrue();

        double[] again = new double[78_125];
        double[] imaginaryAgain = new double[78_125];
        link.renderer(plan, still, 7L, new int[]{1, 0}, null, null)
                .render(again, imaginaryAgain, 0, 0, 1.0);
        assertThat(again).containsExactly(real);
        assertThat(imaginaryAgain).containsExactly(imaginary);
    }
}

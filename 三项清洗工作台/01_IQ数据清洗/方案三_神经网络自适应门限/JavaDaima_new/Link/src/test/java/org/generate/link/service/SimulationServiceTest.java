package org.generate.link.service;

import org.generate.link.TestMat;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SimulationResponse;
import org.generate.link.dto.SnrMode;
import org.generate.link.error.ApiException;
import org.generate.link.experiment.Link4A;
import org.generate.link.experiment.LinkRegistry;
import org.generate.link.experiment.SimLimits;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class SimulationServiceTest {

    private static final double DURATION_MS = 360.0;
    private static final long SEED = 20260101L;

    @TempDir
    Path tempDir;

    private SimulationService service() {
        LinkRegistry registry = new LinkRegistry(List.of(new Link4A()));
        return new SimulationService(registry, new ExperimentPaths(tempDir));
    }

    @Test
    void matCarriesOnlyTheFiveAllowedLabels() throws IOException {
        SimulationResponse result = service().simulate("link4a", request(DURATION_MS, SEED));

        assertThat(result.fileCount()).isEqualTo(1);
        assertThat(result.totalBlocks()).isEqualTo(12);
        assertThat(result.totalSignalBlocks() + result.totalBackgroundBlocks()).isEqualTo(12);
        assertThat(result.totalSignalBlocks()).isGreaterThanOrEqualTo(1);
        assertThat(result.totalBackgroundBlocks()).isGreaterThanOrEqualTo(1);

        Path file = Path.of(result.files().get(0).path());
        TestMat mat = new TestMat(file);
        assertThat(mat.names())
                .as("MAT may only carry fs, block period, snrDb and per-block labels")
                .containsExactly("fs", "blockSamples", "blockMs", "snrDb", "labels", "iq");

        assertThat(mat.scalar("fs")).isEqualTo(48_000.0);
        assertThat(mat.scalar("blockSamples")).isEqualTo(1_440.0);
        assertThat(mat.scalar("blockMs")).isEqualTo(30.0);
        assertThat(mat.scalar("snrDb")).isEqualTo(10.0);

        int[] labels = mat.uint8("labels");
        assertThat(labels).hasSize(12).containsOnly(0, 1);
        assertThat(labels).contains(0, 1);
        assertThat(mat.complex("iq")).isTrue();
        assertThat(mat.doubles("iq")).hasSize(17_280);

        // 噪声标签 0 的块只有噪声（功率 1）；信号标签 1 的块等于噪声 + 突发能量。
        double[] real = mat.doubles("iq");
        double[] imag = mat.imaginary("iq");
        int blockSamples = 1_440;
        for (int block = 0; block < labels.length; block++) {
            double power = power(real, imag, block * blockSamples, blockSamples);
            if (labels[block] == 0) {
                assertThat(power).as("noise-only block " + block).isBetween(0.8, 1.2);
            } else {
                assertThat(power).as("signal block " + block).isBetween(4.0, 12.0);
            }
        }
    }

    @Test
    void noiseIsOneContinuousStreamAcrossBlocks() throws IOException {
        SimulationResponse result = service().simulate("link4a", request(DURATION_MS, SEED));
        TestMat mat = new TestMat(Path.of(result.files().get(0).path()));
        int[] labels = mat.uint8("labels");
        int blockSamples = (int) mat.scalar("blockSamples");
        double[] real = mat.doubles("iq");
        double[] imag = mat.imaginary("iq");

        // 噪声是一条文件级连续流：信号块也照常消耗随机数，纯噪声块直接与这条流逐点相等。
        long fileSeed = SimulationService.fileSeed(SEED, 0);
        Random random = new Random(SeedDeriver.derive(fileSeed, SimulationService.DOMAIN_NOISE, 0));
        double scale = Math.sqrt(SimLimits.NOISE_POWER / 2.0);
        int compared = 0;
        for (int i = 0; i < real.length; i++) {
            double noiseReal = random.nextGaussian() * scale;
            double noiseImag = random.nextGaussian() * scale;
            if (labels[i / blockSamples] == 0) {
                assertThat(real[i]).as("sample %d", i).isEqualTo(noiseReal);
                assertThat(imag[i]).as("sample %d", i).isEqualTo(noiseImag);
                compared++;
            }
        }
        assertThat(compared)
                .as("首块之后仍有纯噪声块，才能证明噪声跨块连续")
                .isGreaterThan(blockSamples);
    }

    @Test
    void sameSeedReproducesIdenticalFiles() throws IOException {
        SimulationResponse first = service().simulate("link4a", request(DURATION_MS, SEED));
        SimulationResponse second = service().simulate("link4a", request(DURATION_MS, SEED));

        assertThat(second.files().get(0).labelsPreview()).isEqualTo(first.files().get(0).labelsPreview());
        assertThat(Files.readAllBytes(Path.of(second.files().get(0).path())))
                .isEqualTo(Files.readAllBytes(Path.of(first.files().get(0).path())));
        assertThat(second.batchId()).isNotEqualTo(first.batchId());
    }

    @Test
    void snrSweepWritesOneFilePerPoint() {
        SimulationResponse result = service().simulate("link4a", sweepRequest(DURATION_MS, 0.0, 10.0, 5.0));

        assertThat(result.snrList()).containsExactly(0.0, 5.0, 10.0);
        assertThat(result.fileCount()).isEqualTo(3);
        assertThat(result.files()).allSatisfy(file -> assertThat(file.fileName()).contains("sweep_snr"));
        assertThat(result.files()).extracting(file -> file.snrDb()).containsExactly(0.0, 5.0, 10.0);
    }

    @Test
    void manualPayloadMustMatchLinkBitLength() {
        SimulationRequest tooLong = new SimulationRequest(
                48_000, DURATION_MS, Map.of("waitMs", 3.5),
                SnrMode.FIXED, 10.0, null, null, null, SEED,
                PayloadMode.MANUAL, "0".repeat(25), "1".repeat(18), "data/test");

        assertThatThrownBy(() -> service().simulate("link4a", tooLong))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("载荷校验失败");
    }

    @Test
    void invalidPlanIsRejected() {
        assertThatThrownBy(() -> service().simulate("link4a", request(0.0, SEED)))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("正的有限秒数");
    }

    @Test
    void sampleBudgetFollowsTheJvmHeapInsteadOfAFixedCap() {
        long expected = (long) (Runtime.getRuntime().maxMemory() * 0.5) / 16;
        assertThat(SimulationService.sampleBudget()).isEqualTo(expected);
        assertThat(SimulationService.sampleBudget())
                .as("固定的 4,000,000 采样点上限已取消")
                .isGreaterThan(4_000_000L);
    }

    private static double power(double[] real, double[] imag, int offset, int length) {
        double sum = 0.0;
        for (int i = 0; i < length; i++) {
            sum += real[offset + i] * real[offset + i] + imag[offset + i] * imag[offset + i];
        }
        return sum / length;
    }

    private static SimulationRequest request(double durationMs, long seed) {
        return new SimulationRequest(
                48_000,
                durationMs,
                Map.of("waitMs", 3.5),
                SnrMode.FIXED,
                10.0,
                null,
                null,
                null,
                seed,
                PayloadMode.RANDOM,
                null,
                null,
                "data/test");
    }

    private static SimulationRequest sweepRequest(double durationMs, double start, double stop, double step) {
        return new SimulationRequest(
                48_000,
                durationMs,
                Map.of("waitMs", 3.5),
                SnrMode.SWEEP,
                null,
                start,
                stop,
                step,
                SEED,
                PayloadMode.RANDOM,
                null,
                null,
                "data/test");
    }
}

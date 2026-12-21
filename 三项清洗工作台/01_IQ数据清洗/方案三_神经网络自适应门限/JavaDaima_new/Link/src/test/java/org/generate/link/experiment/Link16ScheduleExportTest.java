package org.generate.link.experiment;

import org.generate.link.TestMat;
import org.generate.link.dto.FileInfo;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SimulationResponse;
import org.generate.link.dto.SnrMode;
import org.generate.link.service.ExperimentPaths;
import org.generate.link.service.SimulationService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

/** 调度标签文件（{@code xxx.schedule.json}）与 MAT 的一致性。 */
class Link16ScheduleExportTest {

    private static final int FS = 10_000_000;
    private static final double DURATION_MS = 250.0;
    private static final long SEED = 20261203L;
    private static final ObjectMapper JSON = new ObjectMapper();

    @TempDir
    Path tempDir;

    private SimulationService service() {
        return new SimulationService(new LinkRegistry(List.of(new Link16())), new ExperimentPaths(tempDir));
    }

    @Test
    void scheduleSitsNextToMatAndMatchesItsLabels() throws IOException {
        SimulationResponse result = service().simulate("link16", request(Map.of("hopping", "hop"), 3));

        assertThat(result.fileCount()).isEqualTo(1);
        Path mat = Path.of(result.files().get(0).path());
        assertThat(result.files().get(0).sidecarFiles())
                .containsExactly(schedulePath(mat).getFileName().toString());
        checkPair(mat, 3);
    }

    @Test
    void fixedFrequencyKeepsEveryEventOnTheCentreChannel() throws IOException {
        SimulationResponse result = service().simulate("link16", request(Map.of("hopping", "fixed"), 3));
        Path mat = Path.of(result.files().get(0).path());
        checkPair(mat, 3);

        JsonNode schedule = JSON.readTree(schedulePath(mat).toFile());
        assertThat(schedule.get("events").size()).isGreaterThan(0);
        for (JsonNode event : schedule.get("events")) {
            assertThat(event.get("channel").asInt()).isEqualTo(Link16.channelCount(FS) / 2);
            assertThat(event.get("centerOffsetHz").asDouble()).isZero();
        }
    }

    @Test
    void everySweepFileCarriesItsOwnSchedule() throws IOException {
        SimulationResponse result = service().simulate("link16", sweepRequest());
        assertThat(result.fileCount()).isEqualTo(3);

        Set<Long> seeds = new LinkedHashSet<>();
        for (FileInfo file : result.files()) {
            Path mat = Path.of(file.path());
            checkPair(mat, 3);
            seeds.add(file.fileSeed());
            assertThat(JSON.readTree(schedulePath(mat).toFile()).get("matFile").asText())
                    .isEqualTo(mat.getFileName().toString());
        }
        assertThat(seeds).as("每个 SNR 文件用不同的派生种子").hasSize(3);
    }

    @Test
    void scheduleMatchesTheBurstRenderedIntoTheIq() throws IOException {
        SimulationResponse result = service().simulate("link16", request(Map.of("hopping", "hop"), 3));
        Path mat = Path.of(result.files().get(0).path());
        TestMat data = new TestMat(mat);
        double[] real = data.doubles("iq");
        double[] imag = data.imaginary("iq");
        int blockSamples = (int) data.scalar("blockSamples");

        JsonNode schedule = JSON.readTree(schedulePath(mat).toFile());
        assertThat(schedule.get("events").size()).isGreaterThan(0);

        for (JsonNode event : schedule.get("events")) {
            int slotId = event.get("slotId").asInt();
            int start = event.get("startSample").asInt();
            int end = event.get("endSample").asInt();

            double inside = power(real, imag, start, end - start);
            assertThat(inside).as("事件窗口内应有突发能量").isGreaterThan(3.0);

            int slotStart = slotId * blockSamples;
            if (start > slotStart) {
                assertThat(power(real, imag, slotStart, start - slotStart))
                        .as("事件之前的时隙余量只有噪声")
                        .isBetween(0.7, 1.3);
            }
            int slotEnd = (slotId + 1) * blockSamples;
            if (end < slotEnd) {
                assertThat(power(real, imag, end, slotEnd - end))
                        .as("事件之后的保护区间只有噪声")
                        .isBetween(0.7, 1.3);
            }
        }
    }

    @Test
    void exportDoesNotChangeTheWaveform() {
        Link16 link = new Link16();
        Map<String, Object> options = Map.of("hopping", "hop", "packing", "std_dp");
        PlanResponse plan = link.plan(new PlanRequest(FS, 2 * Link16.SLOT_MS, options));
        int[] labels = {0, 1};
        int samples = 2 * 78_125;

        double[] withExportReal = new double[samples];
        double[] withExportImaginary = new double[samples];
        LinkProfile.Artifacts artifacts = link.artifacts(plan, options, SEED, labels, null, null, "probe.mat");
        render(artifacts.renderer(), withExportReal, withExportImaginary, labels.length, 78_125);

        double[] plainReal = new double[samples];
        double[] plainImaginary = new double[samples];
        render(link.renderer(plan, options, SEED, labels, null, null),
                plainReal, plainImaginary, labels.length, 78_125);

        assertThat(artifacts.sidecars()).hasSize(1);
        assertThat(artifacts.sidecars().get(0).suffix()).isEqualTo(Link16ScheduleJson.SUFFIX);
        assertThat(withExportReal).containsExactly(plainReal);
        assertThat(withExportImaginary).containsExactly(plainImaginary);
    }

    @Test
    void otherLinksStillWriteOnlyTheMat() {
        SimulationService service = new SimulationService(
                new LinkRegistry(List.of(new Link4A())), new ExperimentPaths(tempDir));
        SimulationResponse result = service.simulate("link4a", new SimulationRequest(
                48_000, 360.0, Map.of("waitMs", 3.5), SnrMode.FIXED, 10.0, null, null, null, SEED,
                PayloadMode.RANDOM, null, null, "data/test"));

        Path mat = Path.of(result.files().get(0).path());
        assertThat(result.files().get(0).sidecarFiles()).isEmpty();
        assertThat(schedulePath(mat)).doesNotExist();
        assertThat(listDirectory(mat.getParent())).containsExactly(mat.getFileName().toString());
    }

    /** 逐项核对一个 MAT 与它的 .schedule.json。 */
    private void checkPair(Path mat, int configuredNodes) throws IOException {
        Path sidecar = schedulePath(mat);
        assertThat(sidecar).as("每个 MAT 都要有同名 .schedule.json").isRegularFile();

        TestMat data = new TestMat(mat);
        int[] labels = data.uint8("labels");
        int blockSamples = (int) data.scalar("blockSamples");
        int sampleRate = (int) data.scalar("fs");
        long totalSamples = (long) labels.length * blockSamples;

        JsonNode json = JSON.readTree(sidecar.toFile());
        assertThat(json.get("schemaVersion").asInt()).isEqualTo(Link16ScheduleJson.SCHEMA_VERSION);
        assertThat(json.get("matFile").asText()).isEqualTo(mat.getFileName().toString());
        assertThat(json.get("sampleRateHz").asInt()).isEqualTo(sampleRate);
        assertThat(json.get("blockSamples").asInt()).isEqualTo(blockSamples);
        assertThat(json.get("slotCount").asInt()).isEqualTo(labels.length);
        assertThat(json.get("totalSamples").asLong()).isEqualTo(totalSamples);
        assertThat(json.get("configuredNodes").asInt()).isEqualTo(configuredNodes);
        assertThat(json.get("indexBase").asInt()).isZero();

        JsonNode events = json.get("events");
        Set<Integer> eventSlots = new LinkedHashSet<>();
        Set<Integer> nodes = new LinkedHashSet<>();
        int expectedId = 0;
        for (JsonNode event : events) {
            int slotId = event.get("slotId").asInt();
            int start = event.get("startSample").asInt();
            int end = event.get("endSample").asInt();
            int channel = event.get("channel").asInt();

            assertThat(event.get("eventId").asInt()).as("事件编号从 0 连续").isEqualTo(expectedId++);
            assertThat(eventSlots.add(slotId)).as("一个时隙最多一个事件").isTrue();
            assertThat(slotId).isBetween(0, labels.length - 1);
            assertThat(labels[slotId]).as("labels=1 的时隙才有事件").isEqualTo(1);

            assertThat(start).isGreaterThanOrEqualTo(slotId * blockSamples);
            assertThat(end).isGreaterThan(start);
            assertThat(end).isLessThanOrEqualTo((slotId + 1) * blockSamples);
            assertThat((long) end).isLessThanOrEqualTo(totalSamples);

            assertThat(channel).isBetween(0, Link16.channelCount(sampleRate) - 1);
            assertThat(event.get("centerOffsetHz").asDouble())
                    .isEqualTo(Link16.channelOffsetHz(sampleRate, channel));
            nodes.add(event.get("node").asInt());
        }

        List<Integer> signalSlots = new ArrayList<>();
        for (int slot = 0; slot < labels.length; slot++) {
            if (labels[slot] == 1) {
                signalSlots.add(slot);
            }
        }
        assertThat(eventSlots).as("events 的 slotId 集合与 labels=1 完全一致")
                .containsExactlyElementsOf(signalSlots);
        assertThat(json.get("activeNodes").asInt()).as("实际参与节点数")
                .isEqualTo(nodes.size());
        assertThat(nodes).allSatisfy(node -> assertThat(node).isBetween(0, configuredNodes - 1));
    }

    private static void render(LinkProfile.Renderer renderer, double[] real, double[] imaginary,
                               int blocks, int blockSamples) {
        for (int block = 0; block < blocks; block++) {
            renderer.render(real, imaginary, block * blockSamples, block, 1.0);
        }
    }

    private static double power(double[] real, double[] imaginary, int offset, int length) {
        double sum = 0.0;
        for (int i = offset; i < offset + length; i++) {
            sum += real[i] * real[i] + imaginary[i] * imaginary[i];
        }
        return sum / length;
    }

    private static Path schedulePath(Path mat) {
        String name = mat.getFileName().toString();
        return mat.resolveSibling(name.substring(0, name.length() - ".mat".length())
                + Link16ScheduleJson.SUFFIX);
    }

    private static List<String> listDirectory(Path directory) {
        try (var stream = Files.list(directory)) {
            return stream.map(path -> path.getFileName().toString()).sorted().toList();
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    private static SimulationRequest request(Map<String, Object> options, int nodes) {
        Map<String, Object> merged = new java.util.LinkedHashMap<>(options);
        merged.put("packing", "std_dp");
        merged.put("jitter", "on");
        merged.put("nodes", nodes);
        return new SimulationRequest(FS, DURATION_MS, merged, SnrMode.FIXED, 10.0,
                null, null, null, SEED, PayloadMode.RANDOM, null, null, "data/test");
    }

    private static SimulationRequest sweepRequest() {
        return new SimulationRequest(FS, DURATION_MS,
                Map.of("packing", "std_dp", "hopping", "hop", "jitter", "on", "nodes", 3),
                SnrMode.SWEEP, null, 0.0, 10.0, 5.0, SEED,
                PayloadMode.RANDOM, null, null, "data/test");
    }
}

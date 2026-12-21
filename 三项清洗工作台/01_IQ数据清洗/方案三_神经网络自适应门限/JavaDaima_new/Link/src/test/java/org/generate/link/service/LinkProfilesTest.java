package org.generate.link.service;

import org.generate.link.TestMat;
import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SimulationResponse;
import org.generate.link.dto.SnrMode;
import org.generate.link.error.ApiException;
import org.generate.link.experiment.Link11;
import org.generate.link.experiment.Link16;
import org.generate.link.experiment.Link22;
import org.generate.link.experiment.Link4A;
import org.generate.link.experiment.LinkRegistry;
import org.generate.link.experiment.Starlink;
import org.generate.link.repo.StorageInfo;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.tuple;
import static org.assertj.core.api.Assertions.within;

class LinkProfilesTest {

    @TempDir
    Path tempDir;

    private PlanService plans() {
        return new PlanService(registry());
    }

    private SimulationService simulation() {
        return new SimulationService(registry(), new ExperimentPaths(tempDir));
    }

    private static LinkRegistry registry() {
        return new LinkRegistry(List.of(new Link4A(), new Link11(), new Link22(), new Link16(),
                new Starlink()));
    }

    @Test
    void link11PlansMessageStructure() {
        PlanResponse plan = plans().plan("link11", new PlanRequest(12_000, 2_000.0,
                Map.of("frameRate", "fast", "messageFrames", "2", "addressFrames", 2, "gapMs", 2.0)));

        assertThat(plan.valid()).isTrue();
        assertThat(plan.blockMs()).isEqualTo(188.6667);
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("前导", "相位参考", "起始", "数据", "停止", "地址", "块间隔", "信号周期");
        assertThat(plan.segments().get(3).samples()).isEqualTo(320);
        assertThat(plan.blocks()).isEqualTo(11);

        PlanResponse slow = plans().plan("link11", new PlanRequest(12_000, 2_000.0,
                Map.of("frameRate", "slow", "messageFrames", "3", "addressFrames", 0, "gapMs", 0.0)));
        assertThat(slow.valid()).isTrue();
        assertThat(slow.segments().get(7).samples()).isEqualTo(13 * 264);
    }

    @Test
    void link22PlansHfAndUhfProfiles() {
        PlanResponse hf = plans().plan("link22", new PlanRequest(24_000, 1_500.0,
                Map.of("profile", "hf_ff", "rate", "4800")));
        assertThat(hf.valid()).isTrue();
        assertThat(hf.blockMs()).isEqualTo(112.5);
        assertThat(hf.blocks()).isEqualTo(13);
        assertThat(hf.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("数据 1", "微探针 1", "数据 2", "微探针 2", "数据 3", "微探针 3", "信号周期");

        PlanResponse uhf = plans().plan("link22", new PlanRequest(48_000, 200.0,
                Map.of("profile", "uhf_ff", "hopping", "fixed")));
        assertThat(uhf.valid()).isTrue();
        assertThat(uhf.blockMs()).isEqualTo(48.0);
        assertThat(uhf.blocks()).isEqualTo(4);
        assertThat(uhf.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("前导", "数据", "保护间隔", "信号周期");

        PlanResponse wrongRate = plans().plan("link22", new PlanRequest(24_000, 200.0,
                Map.of("profile", "uhf_ff")));
        assertThat(wrongRate.valid()).isFalse();
        assertThat(wrongRate.message()).contains("UHF 剖面采样率只支持");
    }

    @Test
    void link16PlansBeyondFormerSlotLimit() {
        PlanResponse plan = plans().plan("link16", new PlanRequest(10_000_000, 31.25,
                Map.of("hopping", true, "packing", "std_dp")));
        assertThat(plan.valid()).isTrue();
        assertThat(plan.blockMs()).isEqualTo(7.8125);
        assertThat(plan.blocks()).isEqualTo(4);
        assertThat(plan.segments()).extracting(PlanResponse.Segment::label)
                .containsExactly("事件抖动", "同步", "精同步", "报头", "数据", "保护间隔", "信号周期");

        assertThat(plans().plan("link16", new PlanRequest(10_000_000, 200.0, Map.of())).blocks())
                .isEqualTo(26);
        assertThat(plans().plan("link16", new PlanRequest(10_000_000, 125.0, Map.of())).blocks()).isEqualTo(16);
    }

    @Test
    void everyLinkWritesOnlyTheFiveLabels() throws IOException {
        assertFiveLabels(run("link11", 12_000, 1_500.0,
                Map.of("frameRate", "fast", "messageFrames", "2")));
        assertFiveLabels(run("link22", 24_000, 1_500.0,
                Map.of("profile", "hf_ff", "rate", "4800")));
        assertFiveLabels(run("link22", 48_000, 200.0,
                Map.of("profile", "uhf_ff", "hopping", "hop")));
        assertFiveLabels(run("link22", 12_000, 600.0,
                Map.of("profile", "hf_l11")));
        assertFiveLabels(run("link16", 10_000_000, 31.25,
                Map.of("hopping", true, "packing", "std_dp")));
        assertFiveLabels(run("link16", 20_000_000, 31.25,
                Map.of("hopping", false, "packing", "p2dp")));
        assertFiveLabels(run("starlink", 240_000_000, 2.6667, Map.of()));
    }

    @Test
    void planExposesManualDataLengthForCurrentOptions() {
        PlanResponse l4a = plans().plan("link4a", new PlanRequest(48_000, 600.0, Map.of("waitMs", 3.5)));
        assertThat(l4a.payloadFields()).extracting(PayloadField::key, PayloadField::bits)
                .containsExactly(tuple("payloadV", 24), tuple("payloadR", 18));

        PlanResponse l11 = plans().plan("link11", new PlanRequest(12_000, 2_000.0,
                Map.of("messageFrames", "3")));
        assertThat(l11.payloadFields()).singleElement()
                .satisfies(field -> {
                    assertThat(field.key()).isEqualTo("payloadV");
                    assertThat(field.bits()).isEqualTo(72);
                });

        PlanResponse l22 = plans().plan("link22", new PlanRequest(24_000, 1_500.0,
                Map.of("profile", "hf_ff")));
        assertThat(l22.payloadFields()).singleElement()
                .satisfies(field -> assertThat(field.bits()).isEqualTo(288));

        PlanResponse uhf = plans().plan("link22", new PlanRequest(48_000, 200.0,
                Map.of("profile", "uhf_ff", "hopping", "hop")));
        assertThat(uhf.payloadFields()).singleElement()
                .satisfies(field -> assertThat(field.bits()).isEqualTo(288));

        PlanResponse l16 = plans().plan("link16", new PlanRequest(10_000_000, 31.25,
                Map.of("packing", "p2dp")));
        assertThat(l16.payloadFields()).singleElement()
                .satisfies(field -> assertThat(field.bits()).isEqualTo(450));
    }

    @Test
    void manualDataIsAcceptedForEveryDataCarryingLink() {
        String message48 = "010110100011110000001111101001010101101000111100";
        SimulationResponse l11 = runManual("link11", 12_000, 1_500.0,
                Map.of("frameRate", "fast", "messageFrames", "2"), message48, null);
        assertThat(l11.payloadMode()).isEqualTo("MANUAL");
        assertThat(l11.payloadV()).isEqualTo(message48);

        String hex = "0123456789abcdef".repeat(5).substring(0, 72);
        SimulationResponse l22 = runManual("link22", 24_000, 1_500.0,
                Map.of("profile", "hf_ff", "rate", "4800"), hex, null);
        assertThat(l22.payloadV()).hasSize(288).matches("[01]{288}");
        assertThat(l22.payloadV()).startsWith("0000"); // 0x0 -> 0000

        String data225 = "10101".repeat(45);
        SimulationResponse l16 = runManual("link16", 10_000_000, 31.25,
                Map.of("hopping", true, "packing", "std_dp"), data225, null);
        assertThat(l16.payloadV()).isEqualTo(data225);
    }

    @Test
    void manualDataLengthIsCheckedAgainstOptions() {
        assertThatThrownBy(() -> runManual("link11", 12_000, 1_500.0,
                Map.of("messageFrames", "2"), "0".repeat(50), null))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("载荷校验失败");

        assertThatThrownBy(() -> runManual("link22", 48_000, 200.0,
                Map.of("profile", "uhf_ff", "hopping", "fixed"), "0".repeat(480), null))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("载荷校验失败");
    }

    @Test
    void sampleRateIsTypedAndHoppingIsSelected() {
        StorageInfo storage = new StorageInfo(new ExperimentPaths(tempDir));
        ConfigResponse l11 = new Link11().config(storage);
        assertThat(l11.sampleRate().type()).isEqualTo(FieldSpec.Type.NUMBER);
        assertThat(l11.sampleRate().defaultValue()).isEqualTo(12_000.0);
        ConfigResponse l22 = new Link22().config(storage);
        assertThat(l22.sampleRate().type()).isEqualTo(FieldSpec.Type.NUMBER);
        assertThat(l22.sampleRate().defaultValue()).isEqualTo(24_000.0);
        assertThat(l22.sampleRate().hint()).contains("24 kHz");
        ConfigResponse l16 = new Link16().config(storage);
        assertThat(l16.sampleRate().type()).isEqualTo(FieldSpec.Type.NUMBER);
        assertThat(l16.sampleRate().defaultValue()).isEqualTo(20_000_000.0);
        assertThat(l16.duration().unit()).isEqualTo("s");
        assertThat(l16.duration().defaultValue()).isEqualTo(0.03125);
        assertThat(l16.duration().step()).isEqualTo(0.0078125);
        FieldSpec hopping = l16.fields().stream()
                .filter(field -> "hopping".equals(field.key()))
                .findFirst().orElseThrow();
        assertThat(hopping.type()).isEqualTo(FieldSpec.Type.SELECT);
        assertThat(hopping.defaultText()).isEqualTo(Link16.HOP_ON);

        ConfigResponse star = new Starlink().config(storage);
        assertThat(star.sampleRate().type()).isEqualTo(FieldSpec.Type.NUMBER);
        assertThat(star.sampleRate().defaultValue()).isEqualTo(240_000_000.0);
        assertThat(star.sampleRate().min()).isEqualTo(240_000_000.0);
        assertThat(star.sampleRate().max()).isEqualTo(240_000_000.0);
        assertThat(star.duration().unit()).isEqualTo("s");
        assertThat(star.duration().step()).isCloseTo(1.0 / 750.0, within(1e-12));
        assertThat(star.payloadFields()).isEmpty();
    }

    /** 界面一打开就是“配置默认值”那一组参数，这组参数必须能直接规划，不能一进来就报错。 */
    @Test
    void defaultFormPlansForEveryLink() {
        StorageInfo storage = new StorageInfo(new ExperimentPaths(tempDir));
        for (String code : List.of("link4a", "link11", "link22", "link16", "starlink")) {
            ConfigResponse config = registry().get(code).config(storage);
            Map<String, Object> options = new HashMap<>();
            for (FieldSpec field : config.fields()) {
                options.put(field.key(), field.type() == FieldSpec.Type.SELECT
                        ? field.defaultText()
                        : field.defaultValue());
            }
            int sampleRate = config.sampleRate().defaultValue().intValue();
            double durationMs = "s".equals(config.duration().unit())
                    ? config.duration().defaultValue() * 1000.0
                    : config.duration().defaultValue();
            PlanResponse plan = plans().plan(code, new PlanRequest(sampleRate, durationMs, options));
            assertThat(plan.valid()).as(code + " 的默认参数应可规划：" + plan.message()).isTrue();
            assertThat(plan.sampleRate()).as(code + " 取配置里的默认采样率").isEqualTo(sampleRate);
        }
    }

    @Test
    void everyLinkExplainsWhatOneBlockIs() {
        for (String code : List.of("link4a", "link11", "link22", "link16", "starlink")) {
            ConfigResponse config = registry().get(code)
                    .config(new StorageInfo(new ExperimentPaths(tempDir)));
            assertThat(config.duration().hint()).as(code + " 的时长提示").isNotBlank().contains("块");
            assertThat(config.sampleRate().hint()).as(code + " 的采样率提示").isNotBlank();
        }
    }

    @Test
    void segmentTableAddsUpToSignalPeriod() {
        record Case(String link, PlanRequest request) {
        }
        List<Case> cases = List.of(
                new Case("link4a", new PlanRequest(48_000, 600.0, Map.of("waitMs", 3.5))),
                new Case("link11", new PlanRequest(12_000, 2_000.0, Map.of("messageFrames", "2"))),
                new Case("link22", new PlanRequest(24_000, 1_500.0, Map.of("profile", "hf_ff"))),
                new Case("link22", new PlanRequest(48_000, 200.0,
                        Map.of("profile", "uhf_ff", "hopping", "hop"))),
                new Case("link22", new PlanRequest(12_000, 600.0, Map.of("profile", "hf_l11"))),
                new Case("link16", new PlanRequest(10_000_000, 31.25, Map.of("packing", "p4sp"))),
                new Case("starlink", new PlanRequest(240_000_000, 5.3333,
                        Map.of("constellation", "16qam", "cfoHz", 0.0))));
        for (Case item : cases) {
            PlanResponse plan = plans().plan(item.link(), item.request());
            assertThat(plan.valid()).as(item.link()).isTrue();
            long sum = plan.segments().stream()
                    .limit(plan.segments().size() - 1L)
                    .mapToLong(PlanResponse.Segment::samples)
                    .sum();
            assertThat(sum).as(item.link() + " 段合计应等于信号周期")
                    .isEqualTo(plan.totalSamples() / plan.blocks());
        }
    }

    private SimulationResponse run(String link, int sampleRate, double durationMs,
                                   Map<String, Object> options) {
        SimulationRequest request = new SimulationRequest(
                sampleRate, durationMs, options,
                SnrMode.FIXED, 10.0, null, null, null, 42L,
                PayloadMode.RANDOM, null, null, "data/profiles");
        return simulation().simulate(link, request);
    }

    private SimulationResponse runManual(String link, int sampleRate, double durationMs,
                                         Map<String, Object> options, String v, String r) {
        SimulationRequest request = new SimulationRequest(
                sampleRate, durationMs, options,
                SnrMode.FIXED, 10.0, null, null, null, 42L,
                PayloadMode.MANUAL, v, r, "data/profiles");
        return simulation().simulate(link, request);
    }

    private static void assertFiveLabels(SimulationResponse result) throws IOException {
        assertThat(result.fileCount()).isEqualTo(1);
        Path file = Path.of(result.files().get(0).path());
        TestMat mat = new TestMat(file);
        assertThat(mat.names()).containsExactly("fs", "blockSamples", "blockMs", "snrDb", "labels", "iq");
        int[] labels = mat.uint8("labels");
        assertThat(labels).hasSize(result.plan().blocks()).contains(0, 1);
        double[] iq = mat.doubles("iq");
        assertThat(iq).hasSize((int) result.plan().totalSamples());
        for (double value : iq) {
            assertThat(value).isFinite();
        }
    }
}


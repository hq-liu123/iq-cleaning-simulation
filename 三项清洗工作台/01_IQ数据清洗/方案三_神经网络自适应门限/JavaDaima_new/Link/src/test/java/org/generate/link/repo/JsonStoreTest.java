package org.generate.link.repo;

import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.PresetRequest;
import org.generate.link.dto.PresetResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SnrMode;
import org.generate.link.service.ExperimentPaths;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.json.JsonMapper;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class JsonStoreTest {

    @TempDir
    Path tempDir;

    private StorageInfo storage() {
        StorageInfo storage = new StorageInfo(new ExperimentPaths(tempDir));
        storage.init();
        return storage;
    }

    @Test
    void presetsSurviveReloadAndStayPerLink() {
        JsonMapper mapper = JsonMapper.builder().build();
        StorageInfo storage = storage();
        PresetStore store = new PresetStore(mapper, storage);

        PresetResponse created = store.create(new PresetRequest("首条", "link4a",
                request(3.5, 360.0), "data/iq"));
        assertThat(created.id()).isNotBlank();
        assertThat(created.link()).isEqualTo("link4a");
        assertThat(created.updatedAt()).isPositive();
        assertThat(Files.isRegularFile(tempDir.resolve("data/presets.json"))).isTrue();

        PresetStore afterRestart = new PresetStore(mapper, storage);
        assertThat(afterRestart.list("link4a")).extracting(PresetResponse::name).containsExactly("首条");
        assertThat(afterRestart.list("link16")).isEmpty();
        assertThat(afterRestart.list(null)).extracting(PresetResponse::name).containsExactly("首条");
        assertThat(afterRestart.find(created.id())).isPresent();

        PresetResponse updated = afterRestart.update(created.id(),
                new PresetRequest("改名", "link4a", request(5.0, 600.0), "data/iq2")).orElseThrow();
        assertThat(updated.name()).isEqualTo("改名");
        assertThat(waitMs(updated.params())).isEqualTo(5.0);
        assertThat(updated.params().durationMs()).isEqualTo(600.0);
        assertThat(updated.outputPath()).isEqualTo("data/iq2");

        assertThat(new PresetStore(mapper, storage).find(created.id()).orElseThrow().name())
                .isEqualTo("改名");

        assertThat(afterRestart.delete(created.id())).isTrue();
        assertThat(new PresetStore(mapper, storage).list("link4a")).isEmpty();
    }

    @Test
    void settingsSurviveReloadThroughJsonFile() {
        JsonMapper mapper = JsonMapper.builder().build();
        StorageInfo storage = storage();

        SettingsStore settings = new SettingsStore(mapper, storage);
        assertThat(settings.get("output.path")).isEmpty();

        settings.put("output.path", "data/iq");
        assertThat(Files.isRegularFile(tempDir.resolve("data/settings.json"))).isTrue();
        assertThat(new SettingsStore(mapper, storage).get("output.path")).contains("data/iq");

        settings.put("output.path", "data/iq-b");
        assertThat(new SettingsStore(mapper, storage).get("output.path")).contains("data/iq-b");
    }

    private static double waitMs(SimulationRequest params) {
        return ((Number) params.options().get("waitMs")).doubleValue();
    }

    private static SimulationRequest request(double waitMs, double durationMs) {
        return new SimulationRequest(
                48_000,
                durationMs,
                Map.of("waitMs", waitMs),
                SnrMode.FIXED,
                6.0,
                null,
                null,
                null,
                20260101L,
                PayloadMode.RANDOM,
                null,
                null,
                "data/iq");
    }
}

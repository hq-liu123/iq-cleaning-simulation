package org.generate.link.repo;

import org.generate.link.dto.PresetRequest;
import org.generate.link.dto.PresetResponse;
import org.generate.link.experiment.Link4A;
import org.springframework.stereotype.Repository;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;

import static org.generate.link.experiment.SimLimits.DEFAULT_OUTPUT_PATH;

/**
 * 预设的 JSON 文件持久化，文件为 data/presets.json。
 * 落盘细节（临时文件 + 原子替换、损坏备份）由 {@link JsonFileStore} 统一处理。
 */
@Repository
public class PresetStore extends JsonFileStore<List<PresetEntry>> {

    private static final TypeReference<List<PresetEntry>> PRESET_LIST = new TypeReference<>() { };

    public PresetStore(ObjectMapper mapper, StorageInfo storage) {
        super(mapper, storage.dataDir().resolve("presets.json"));
    }

    @Override
    protected List<PresetEntry> empty() {
        return new ArrayList<>();
    }

    @Override
    protected TypeReference<List<PresetEntry>> type() {
        return PRESET_LIST;
    }

    @Override
    protected String name() {
        return "预设";
    }

    public synchronized List<PresetResponse> list(String link) {
        String code = normalizeLink(link);
        return load().stream()
                .filter(entry -> normalizeLink(entry.link()).equals(code))
                .sorted(Comparator.comparingLong(PresetEntry::updatedAt).reversed()
                        .thenComparing(PresetEntry::name))
                .map(PresetEntry::toResponse)
                .toList();
    }

    /** 旧预设没有 link 字段，按 Link4A 处理。 */
    public static String normalizeLink(String link) {
        return link == null || link.isBlank() ? Link4A.CODE : link.trim().toLowerCase(Locale.ROOT);
    }

    public synchronized Optional<PresetResponse> find(String id) {
        return load().stream()
                .filter(entry -> entry.id().equals(id))
                .findFirst()
                .map(PresetEntry::toResponse);
    }

    public synchronized PresetResponse create(PresetRequest request) {
        PresetEntry entry = entry(UUID.randomUUID().toString(), request);
        load().add(entry);
        save();
        return entry.toResponse();
    }

    public synchronized Optional<PresetResponse> update(String id, PresetRequest request) {
        List<PresetEntry> current = load();
        for (int i = 0; i < current.size(); i++) {
            if (current.get(i).id().equals(id)) {
                PresetEntry updated = entry(id, request);
                current.set(i, updated);
                save();
                return Optional.of(updated.toResponse());
            }
        }
        return Optional.empty();
    }

    public synchronized boolean delete(String id) {
        boolean removed = load().removeIf(entry -> entry.id().equals(id));
        if (removed) {
            save();
        }
        return removed;
    }

    /** 新建与覆盖共用同一套字段整理：名称去空白、链路归一化、输出路径回落默认值。 */
    private static PresetEntry entry(String id, PresetRequest request) {
        return new PresetEntry(id, request.name().trim(), normalizeLink(request.link()),
                request.params(), outputPath(request), System.currentTimeMillis());
    }

    private static String outputPath(PresetRequest request) {
        String value = request.outputPath();
        if (value == null || value.isBlank()) {
            value = request.params().outputPath();
        }
        if (value == null || value.isBlank()) {
            value = DEFAULT_OUTPUT_PATH;
        }
        return value.trim().replace('\\', '/');
    }
}

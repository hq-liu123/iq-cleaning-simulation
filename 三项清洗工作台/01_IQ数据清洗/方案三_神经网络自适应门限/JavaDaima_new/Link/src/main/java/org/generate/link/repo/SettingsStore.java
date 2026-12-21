package org.generate.link.repo;

import org.springframework.stereotype.Repository;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;

/**
 * 简单键值设置的 JSON 文件持久化，文件为 data/settings.json，当前保存默认输出路径。
 */
@Repository
public class SettingsStore extends JsonFileStore<Map<String, String>> {

    private static final TypeReference<Map<String, String>> SETTINGS_MAP = new TypeReference<>() { };

    public SettingsStore(ObjectMapper mapper, StorageInfo storage) {
        super(mapper, storage.dataDir().resolve("settings.json"));
    }

    @Override
    protected Map<String, String> empty() {
        return new LinkedHashMap<>();
    }

    @Override
    protected TypeReference<Map<String, String>> type() {
        return SETTINGS_MAP;
    }

    @Override
    protected String name() {
        return "设置";
    }

    public synchronized Optional<String> get(String key) {
        return Optional.ofNullable(load().get(key));
    }

    public synchronized void put(String key, String value) {
        load().put(key, value);
        save();
    }
}

package org.generate.link.repo;

import org.generate.link.util.AtomicFiles;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

/**
 * data/ 下的 JSON 文件存储：懒加载、损坏自动备份、写临时文件后原子替换。
 *
 * <p>预设与设置共用同一套落盘细节，子类只决定文件内容的结构、空值与中文名。
 * 读到的值由子类直接修改，改完调用 {@link #save()} 落盘。</p>
 *
 * @param <T> 文件里保存的 JSON 结构
 */
abstract class JsonFileStore<T> {

    private static final Logger log = LoggerFactory.getLogger(JsonFileStore.class);

    private final ObjectMapper mapper;
    private final Path file;

    private T value;
    private boolean loaded;

    JsonFileStore(ObjectMapper mapper, Path file) {
        this.mapper = mapper;
        this.file = file;
    }

    /** 文件不存在或无法解析时使用的空值。 */
    protected abstract T empty();

    /** 文件内容的类型；Jackson 需要它才能在泛型上反序列化。 */
    protected abstract TypeReference<T> type();

    /** 错误与日志里用的中文名，例如“预设”。 */
    protected abstract String name();

    /** 当前值，首次调用时从磁盘读取；返回值可直接修改，改完调用 {@link #save()}。 */
    protected final synchronized T load() {
        if (loaded) {
            return value;
        }
        T read = empty();
        if (Files.isRegularFile(file)) {
            try {
                T parsed = mapper.readValue(file.toFile(), type());
                if (parsed != null) {
                    read = parsed;
                }
            } catch (RuntimeException e) {
                quarantine(e);
            }
        }
        value = read;
        loaded = true;
        return value;
    }

    protected final synchronized void save() {
        try {
            Files.createDirectories(file.getParent());
            AtomicFiles.write(file, temp ->
                    mapper.writerWithDefaultPrettyPrinter().writeValue(temp.toFile(), value));
        } catch (IOException e) {
            throw new IllegalStateException("保存" + name() + "失败：" + file, e);
        }
    }

    /** 损坏的文件改名留档，避免下次读取时反复失败，也不丢原内容。 */
    private void quarantine(RuntimeException cause) {
        Path backup = file.resolveSibling(file.getFileName() + ".corrupt-" + System.currentTimeMillis());
        try {
            Files.move(file, backup, StandardCopyOption.REPLACE_EXISTING);
            log.warn("{}文件无法解析，已备份到 {}：{}", name(), backup, cause.toString());
        } catch (IOException e) {
            log.warn("{}文件无法解析，且备份失败：{}", name(), cause.toString());
        }
    }
}

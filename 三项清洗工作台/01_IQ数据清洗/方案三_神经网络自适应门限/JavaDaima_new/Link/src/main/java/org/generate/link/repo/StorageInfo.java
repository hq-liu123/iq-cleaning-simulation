package org.generate.link.repo;

import jakarta.annotation.PostConstruct;
import org.generate.link.service.ExperimentPaths;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * 本地存储位置信息。预设与设置都以 JSON 文件形式保存在项目 data/ 目录下，
 * 不再依赖任何数据库驱动，重启后仍可恢复。
 */
@Component
public class StorageInfo {

    private static final Logger log = LoggerFactory.getLogger(StorageInfo.class);

    private final Path dataDir;

    public StorageInfo(ExperimentPaths paths) {
        this.dataDir = paths.projectRoot().resolve("data");
    }

    @PostConstruct
    public void init() {
        try {
            Files.createDirectories(dataDir);
        } catch (IOException e) {
            throw new IllegalStateException("无法创建 data 目录：" + dataDir, e);
        }
        log.info("预设与设置存储使用 JSON 文件：{}", dataDir);
    }

    public Path dataDir() {
        return dataDir;
    }

    public String backend() {
        return "JSON 文件";
    }

    public String location() {
        return dataDir.toString();
    }
}

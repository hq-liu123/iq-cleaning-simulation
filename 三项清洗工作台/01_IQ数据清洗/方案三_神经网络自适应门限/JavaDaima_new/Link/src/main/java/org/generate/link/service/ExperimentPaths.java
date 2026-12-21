package org.generate.link.service;

import org.generate.link.error.ApiException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

import static org.generate.link.experiment.SimLimits.DEFAULT_OUTPUT_PATH;
import static org.generate.link.experiment.SimLimits.MAX_OUTPUT_PATH_LENGTH;

/**
 * 输出路径解析：
 * <ul>
 *   <li>项目相对路径：相对项目根目录解析，拒绝 .. 越界；</li>
 *   <li>本机绝对路径：允许本机磁盘路径，拒绝 UNC/网络共享路径；</li>
 *   <li>两种形式都会创建目录，并由设置/预设原样保存，重启后恢复。</li>
 * </ul>
 */
@Component
public class ExperimentPaths {

    private final Path projectRoot;

    public ExperimentPaths() {
        this(Path.of(System.getProperty("user.dir")));
    }

    /** 供测试指定隔离根目录。 */
    public ExperimentPaths(Path projectRoot) {
        this.projectRoot = projectRoot.toAbsolutePath().normalize();
    }

    public Path projectRoot() {
        return projectRoot;
    }

    public Path resolveOutput(String requested) {
        String raw = requested == null || requested.isBlank() ? DEFAULT_OUTPUT_PATH : requested.trim();
        raw = raw.replace('\\', '/');
        if (raw.length() > MAX_OUTPUT_PATH_LENGTH) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path",
                    "输出路径不能超过 " + MAX_OUTPUT_PATH_LENGTH + " 个字符");
        }
        if (raw.startsWith("//")) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path",
                    "输出路径不支持 UNC/网络共享路径，请使用本机磁盘路径");
        }

        Path input;
        try {
            input = Path.of(raw);
        } catch (InvalidPathException e) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path", "输出路径包含非法字符");
        }

        if (input.isAbsolute()) {
            Path target = input.normalize();
            if (target.equals(target.getRoot()) || target.equals(projectRoot)) {
                throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path",
                        "输出路径不能是磁盘根目录或项目根目录");
            }
            createDirectories(target);
            return target;
        }
        if (input.getRoot() != null) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path",
                    "输出路径不能使用盘符相对形式，请使用完整绝对路径或项目相对路径");
        }

        Path normalized = input.normalize();
        if (normalized.toString().isEmpty() || normalized.startsWith("..")) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path", "输出路径不能越出项目目录");
        }
        Path target = projectRoot.resolve(normalized).normalize();
        if (!target.startsWith(projectRoot) || target.equals(projectRoot)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_output_path",
                    "输出路径不能是项目根目录或越出项目目录");
        }
        createDirectories(target);
        return target;
    }

    private static void createDirectories(Path target) {
        try {
            Files.createDirectories(target);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "output_path_failed",
                    "无法创建输出目录：" + target);
        }
    }
}

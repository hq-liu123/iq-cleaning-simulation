package org.generate.link.util;

import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

/**
 * “同目录临时文件 + 原子替换”的统一实现。
 *
 * <p>MAT、调度标签与 data/ 下的 JSON 都走这一份：先写 {@code .<名字>.<uuid>.tmp}，
 * 成功后才替换目标，失败时删掉临时文件，目标文件保持原样。</p>
 */
public final class AtomicFiles {

    private AtomicFiles() {
    }

    /** 目标同目录下的隐藏临时文件路径。 */
    public static Path tempFor(Path target) {
        Path absolute = target.toAbsolutePath().normalize();
        return absolute.resolveSibling("." + absolute.getFileName() + "." + UUID.randomUUID() + ".tmp");
    }

    /** 用临时文件替换目标：支持时原子替换，不支持时退回普通替换。 */
    public static void replace(Path temp, Path target) throws IOException {
        try {
            Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING,
                    StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException | FileAlreadyExistsException e) {
            Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING);
        }
    }

    /** 字节内容落盘。 */
    public static void write(Path target, byte[] content) throws IOException {
        write(target, temp -> Files.write(temp, content));
    }

    /** 回调式落盘（例如 Jackson 直接写文件）；回调失败时临时文件会被清理。 */
    public static void write(Path target, Writer writer) throws IOException {
        Path temp = tempFor(target);
        try {
            writer.write(temp);
            replace(temp, target);
        } catch (IOException | RuntimeException e) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException ignored) {
                // 临时文件清不掉不改变结果：目标文件没有被替换。
            }
            throw e;
        }
    }

    /** 把内容写到临时文件。 */
    @FunctionalInterface
    public interface Writer {

        void write(Path temp) throws IOException;
    }
}

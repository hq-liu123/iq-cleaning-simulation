package org.generate.link.service;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

/**
 * 每次生成使用唯一批次目录名，避免相同种子/SNR 但参数不同的结果互相覆盖。
 * 批次名只用于命名，不参与 IQ、标签或逐块种子的计算。
 */
public final class BatchIds {

    private static final DateTimeFormatter FORMAT =
            DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss-SSS");

    private BatchIds() {
    }

    public static String next() {
        String suffix = UUID.randomUUID().toString().replace("-", "").substring(0, 8);
        return "batch-" + LocalDateTime.now().format(FORMAT) + "-" + suffix;
    }
}

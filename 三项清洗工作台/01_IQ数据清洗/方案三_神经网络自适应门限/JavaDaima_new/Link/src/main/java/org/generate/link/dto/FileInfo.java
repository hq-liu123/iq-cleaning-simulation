package org.generate.link.dto;

import java.util.List;

/** 单个 SNR 输出文件的统计与可复现信息。 */
public record FileInfo(
        String fileName,
        String path,
        long bytes,
        int blockCount,
        int signalBlocks,
        double snrDb,
        long fileSeed,
        String labelsPreview,
        /** 与 MAT 同目录的附加文件（例如 Link 16 的 .schedule.json），其它链路为空。 */
        List<String> sidecarFiles
) {
}

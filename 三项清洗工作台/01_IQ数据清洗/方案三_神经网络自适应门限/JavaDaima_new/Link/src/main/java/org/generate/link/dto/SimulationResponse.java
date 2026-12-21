package org.generate.link.dto;

import java.util.List;

/** 合成实验的聚合结果。 */
public record SimulationResponse(
        String link,
        PlanResponse plan,

        String batchId,
        String batchDirectory,

        String snrMode,
        List<Double> snrList,

        String payloadMode,
        String payloadV,
        String payloadR,
        String payloadNote,

        long seed,
        int totalBlocks,
        int totalSignalBlocks,
        int totalBackgroundBlocks,
        long totalSamples,
        long totalBytes,
        int fileCount,

        List<FileInfo> files,
        String indexConvention,
        String note
) {
}

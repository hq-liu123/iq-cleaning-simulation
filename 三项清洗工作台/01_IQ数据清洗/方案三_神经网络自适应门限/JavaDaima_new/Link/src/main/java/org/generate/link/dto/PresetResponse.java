package org.generate.link.dto;

/** 已保存预设的返回结构。 */
public record PresetResponse(
        String id,
        String name,
        String link,
        SimulationRequest params,
        String outputPath,
        long updatedAt
) {
}

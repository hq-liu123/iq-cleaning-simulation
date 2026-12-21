package org.generate.link.repo;

import org.generate.link.dto.PresetResponse;
import org.generate.link.dto.SimulationRequest;

/** presets.json 中的一条预设记录。 */
public record PresetEntry(
        String id,
        String name,
        String link,
        SimulationRequest params,
        String outputPath,
        long updatedAt
) {

    public PresetResponse toResponse() {
        return new PresetResponse(id, name, link, params, outputPath, updatedAt);
    }
}

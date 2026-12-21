package org.generate.link.dto;

/** 当前设置与本地存储信息。 */
public record SettingsResponse(
        String outputPath,
        String defaultOutputPath,
        String storageBackend,
        String storageLocation
) {
}

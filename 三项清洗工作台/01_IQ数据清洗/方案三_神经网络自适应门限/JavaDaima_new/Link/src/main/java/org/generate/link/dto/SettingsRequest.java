package org.generate.link.dto;

import jakarta.validation.constraints.Size;

/** 保存默认输出路径。空值表示恢复默认 data/iq。 */
public record SettingsRequest(
        @Size(max = 200, message = "输出路径不能超过 200 个字符")
        String outputPath
) {
}

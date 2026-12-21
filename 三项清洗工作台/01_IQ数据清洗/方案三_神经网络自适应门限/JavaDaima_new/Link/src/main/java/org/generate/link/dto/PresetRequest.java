package org.generate.link.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/** 保存参数预设：链路 + 名称 + 完整实验参数 + 输出路径。 */
public record PresetRequest(
        @NotBlank(message = "预设名称不能为空")
        @Size(max = 60, message = "预设名称不能超过 60 个字符")
        String name,

        String link,

        @NotNull(message = "预设参数不能为空")
        @Valid
        SimulationRequest params,

        @Size(max = 200, message = "输出路径不能超过 200 个字符")
        String outputPath
) {
}

package org.generate.link.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.util.Map;

/**
 * 一次合成实验的完整输入。
 *
 * <p>采样率、总时长与链路私有选项由客户端给出；块数由时长按块长反推，不在输入里出现。
 * 信道固定为 AWGN。</p>
 */
public record SimulationRequest(
        @NotNull(message = "采样率不能为空")
        Integer sampleRate,

        @NotNull(message = "时长不能为空")
        Double durationMs,

        Map<String, Object> options,

        @NotNull(message = "SNR 模式不能为空")
        SnrMode snrMode,

        @DecimalMin(value = "-20.0", message = "SNR 不能小于 -20 dB")
        @DecimalMax(value = "40.0", message = "SNR 不能超过 40 dB")
        Double snrDb,

        @DecimalMin(value = "-20.0", message = "SNR 起始值不能小于 -20 dB")
        @DecimalMax(value = "40.0", message = "SNR 起始值不能超过 40 dB")
        Double snrStart,

        @DecimalMin(value = "-20.0", message = "SNR 终止值不能小于 -20 dB")
        @DecimalMax(value = "40.0", message = "SNR 终止值不能超过 40 dB")
        Double snrStop,

        @DecimalMin(value = "0.1", message = "SNR 步长不能小于 0.1 dB")
        @DecimalMax(value = "20.0", message = "SNR 步长不能超过 20 dB")
        Double snrStep,

        @NotNull(message = "随机种子不能为空")
        Long seed,

        @NotNull(message = "载荷模式不能为空")
        PayloadMode payloadMode,

        @Size(max = 4096, message = "自定义数据不能超过 4096 个字符")
        @Pattern(regexp = "^[0-9a-fA-F\\s]*$", message = "自定义数据只能是 0/1 位串或十六进制字符")
        String payloadV,

        @Size(max = 4096, message = "自定义数据不能超过 4096 个字符")
        @Pattern(regexp = "^[0-9a-fA-F\\s]*$", message = "自定义数据只能是 0/1 位串或十六进制字符")
        String payloadR,

        @Size(max = 200, message = "输出路径不能超过 200 个字符")
        String outputPath
) {

    /** 规划请求只是本记录的子集；plan 与 simulate 走同一套采样率/时长/选项换算。 */
    public PlanRequest planRequest() {
        return new PlanRequest(sampleRate, durationMs, options);
    }
}

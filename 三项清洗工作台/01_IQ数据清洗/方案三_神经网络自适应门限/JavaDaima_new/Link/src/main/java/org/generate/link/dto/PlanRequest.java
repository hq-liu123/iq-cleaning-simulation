package org.generate.link.dto;

import jakarta.validation.constraints.NotNull;

import java.util.Map;

/**
 * 规划请求：采样率、总时长与链路私有选项。
 *
 * <p>时长以毫秒为单位，后端按块长（一次突发）反推块数；链路私有选项以字符串键值给出，
 * 由对应链路解析与校验，前端不需要了解各链路的换算细节。</p>
 */
public record PlanRequest(
        @NotNull(message = "采样率不能为空")
        Integer sampleRate,

        @NotNull(message = "时长不能为空")
        Double durationMs,

        Map<String, Object> options
) {
}

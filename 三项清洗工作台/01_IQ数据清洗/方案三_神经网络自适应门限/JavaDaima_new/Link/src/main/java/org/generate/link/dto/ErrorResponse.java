package org.generate.link.dto;

/** 统一结构化错误响应。 */
public record ErrorResponse(
        String timestamp,
        int status,
        String code,
        String message,
        Object details,
        String path
) {
}

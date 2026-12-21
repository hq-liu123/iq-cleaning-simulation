package org.generate.link.dto;

import java.util.List;

/** 前端启动时读取的链路描述：可调范围、链路私有字段与选项。 */
public record ConfigResponse(
        String link,
        String name,
        String experimentName,
        String channelNote,

        FieldSpec sampleRate,
        FieldSpec duration,
        List<FieldSpec> fields,

        boolean manualPayload,
        List<PayloadField> payloadFields,

        List<Option> snrModes,
        List<Option> payloadModes,
        double snrMinDb,
        double snrMaxDb,
        double minSnrStepDb,
        int maxScanPoints,

        String defaultOutputPath,
        String storageBackend,
        String storageLocation
) {
}

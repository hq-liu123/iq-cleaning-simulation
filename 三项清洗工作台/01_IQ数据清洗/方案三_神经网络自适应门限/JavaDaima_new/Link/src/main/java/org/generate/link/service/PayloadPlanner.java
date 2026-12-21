package org.generate.link.service;

import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.error.ApiException;
import org.springframework.http.HttpStatus;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * 自定义数据校验与随机载荷生成。
 *
 * <p>自定义数据可以是等长的 0/1 位串，也可以是 {@code ceil(bits/4)} 个十六进制字符；
 * 统一转换成 0/1 位串后交给链路渲染。随机载荷按“块索引 + 域”派生子种子。</p>
 */
public final class PayloadPlanner {

    private PayloadPlanner() {
    }

    /** 手动模式返回 字段名 → 位串；随机模式返回 null。 */
    public static Map<String, String> manualOrNull(SimulationRequest request, List<PayloadField> fields) {
        if (request.payloadMode() != PayloadMode.MANUAL) {
            return null;
        }
        if (fields == null || fields.isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "no_manual_payload",
                    "当前链路或剖面不发送自定义数据，请改回随机载荷");
        }

        List<Map<String, Object>> problems = new ArrayList<>();
        Map<String, String> values = new LinkedHashMap<>();
        for (PayloadField field : fields) {
            String raw = "payloadR".equals(field.key()) ? request.payloadR() : request.payloadV();
            String bits = normalize(raw, field, problems);
            if (bits != null) {
                values.put(field.key(), bits);
            }
        }
        if (!problems.isEmpty()) {
            Map<String, Object> details = new LinkedHashMap<>();
            details.put("fields", problems);
            StringBuilder message = new StringBuilder("载荷校验失败：");
            for (int i = 0; i < problems.size(); i++) {
                if (i > 0) {
                    message.append("；");
                }
                message.append(problems.get(i).get("field")).append(' ').append(problems.get(i).get("expected"));
            }
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_payload", message.toString(), details);
        }
        return values;
    }

    /** 返回 0/1 位串；非法时把问题登记到 problems 并返回 null。 */
    private static String normalize(String raw, PayloadField field, List<Map<String, Object>> problems) {
        int bits = field.bits();
        String text = raw == null ? "" : raw.replaceAll("\\s+", "");
        if (text.isEmpty()) {
            problems.add(problem(field, bits, 0, "为空"));
            return null;
        }
        if (text.matches("[01]+")) {
            if (text.length() == bits) {
                return text;
            }
            problems.add(problem(field, bits, text.length(), "位串长度不符"));
            return null;
        }
        int hexLength = (bits + 3) / 4;
        if (text.matches("[0-9a-fA-F]+") && text.length() == hexLength) {
            StringBuilder expanded = new StringBuilder(hexLength * 4);
            for (int i = 0; i < text.length(); i++) {
                int value = Character.digit(text.charAt(i), 16);
                expanded.append((value & 8) != 0 ? '1' : '0')
                        .append((value & 4) != 0 ? '1' : '0')
                        .append((value & 2) != 0 ? '1' : '0')
                        .append((value & 1) != 0 ? '1' : '0');
            }
            return expanded.substring(0, bits);
        }
        problems.add(problem(field, bits, text.length(),
                "既不是 " + bits + " 位 0/1，也不是 " + hexLength + " 个十六进制字符"));
        return null;
    }

    private static Map<String, Object> problem(PayloadField field, int bits, int actual, String reason) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("field", field.label());
        item.put("expected", "需 " + bits + " 位 0/1 或 " + ((bits + 3) / 4) + " 个十六进制字符");
        item.put("actual", reason + "（" + actual + " 个字符）");
        return item;
    }

    public static String randomBits(long seed, int length) {
        Random random = new Random(seed);
        StringBuilder bits = new StringBuilder(length);
        for (int i = 0; i < length; i++) {
            bits.append(random.nextBoolean() ? '1' : '0');
        }
        return bits.toString();
    }
}

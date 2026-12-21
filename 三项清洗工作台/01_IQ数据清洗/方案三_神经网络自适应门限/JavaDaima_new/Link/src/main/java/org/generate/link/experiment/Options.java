package org.generate.link.experiment;

import java.util.Map;

/** 从链路私有选项里读取数值/字符串/开关，缺失或非法时回落默认值。 */
public final class Options {

    private Options() {
    }

    public static double number(Map<String, Object> options, String key, double fallback) {
        if (options == null) {
            return fallback;
        }
        Object value = options.get(key);
        if (value instanceof Number number) {
            return number.doubleValue();
        }
        if (value instanceof String text) {
            try {
                return Double.parseDouble(text.trim());
            } catch (NumberFormatException ignored) {
                return fallback;
            }
        }
        return fallback;
    }

    public static int integer(Map<String, Object> options, String key, int fallback) {
        return (int) Math.round(number(options, key, fallback));
    }

    public static String text(Map<String, Object> options, String key, String fallback) {
        if (options == null) {
            return fallback;
        }
        Object value = options.get(key);
        return value == null ? fallback : String.valueOf(value);
    }
}

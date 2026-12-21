package org.generate.link.dto;

import java.util.List;
import java.util.Map;

/**
 * 链路私有参数的界面描述：前端按此渲染表单，不在前端写死字段。
 *
 * <p>{@code showWhen} 用于条件字段（例如 Link 22 的 UHF 剖面才显示传输方式），
 * 键为其它字段的 key，值为该字段需取的字符串值。目前只有两种控件：
 * NUMBER 用 {@code defaultValue/min/max/step/precision}，SELECT 用
 * {@code defaultText/options}。</p>
 */
public record FieldSpec(
        String key,
        String label,
        String unit,
        String hint,
        Type type,
        Double defaultValue,
        String defaultText,
        Double min,
        Double max,
        Double step,
        Integer precision,
        List<FieldOption> options,
        Map<String, String> showWhen
) {

    public enum Type {
        NUMBER, SELECT
    }

    public static FieldSpec number(String key, String label, String unit, String hint,
                                   double defaultValue, double min, double max, double step) {
        return new FieldSpec(key, label, unit, hint, Type.NUMBER, defaultValue, null,
                min, max, step, null, null, null);
    }

    public static FieldSpec select(String key, String label, String hint,
                                   String defaultValue, List<FieldOption> options) {
        return new FieldSpec(key, label, null, hint, Type.SELECT, null, defaultValue,
                null, null, null, null, options, null);
    }

    public FieldSpec when(String otherKey, String expected) {
        return new FieldSpec(key, label, unit, hint, type, defaultValue, defaultText, min, max, step,
                precision, options, Map.of(otherKey, expected));
    }

    /** 选项；{@code sampleRates} 非空表示选中该选项后采样率应吸附到这些档位。 */
    public record FieldOption(String value, String label, String hint, List<Integer> sampleRates) {

        public static FieldOption of(String value, String label) {
            return new FieldOption(value, label, null, null);
        }

        public static FieldOption of(String value, String label, String hint) {
            return new FieldOption(value, label, hint, null);
        }

        public static FieldOption of(String value, String label, String hint, List<Integer> sampleRates) {
            return new FieldOption(value, label, hint, sampleRates);
        }
    }
}

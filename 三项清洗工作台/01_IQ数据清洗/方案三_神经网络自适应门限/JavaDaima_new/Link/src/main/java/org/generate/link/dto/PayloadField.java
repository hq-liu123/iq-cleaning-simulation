package org.generate.link.dto;

/**
 * 手动数据的一个字段。
 *
 * <p>{@code key} 是请求里的字段名（{@code payloadV} 或 {@code payloadR}），
 * {@code bits} 是当前选项下的位长；内容既可以是等长的 0/1 位串，
 * 也可以是 {@code ceil(bits/4)} 个十六进制字符。</p>
 */
public record PayloadField(String key, String label, int bits) {

    public static PayloadField v(String label, int bits) {
        return new PayloadField("payloadV", label, bits);
    }

    public static PayloadField r(String label, int bits) {
        return new PayloadField("payloadR", label, bits);
    }
}

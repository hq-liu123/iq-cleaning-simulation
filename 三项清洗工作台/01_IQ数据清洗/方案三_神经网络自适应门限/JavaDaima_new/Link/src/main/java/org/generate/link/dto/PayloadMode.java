package org.generate.link.dto;

/** 载荷来源：随机二进制或手动输入。 */
public enum PayloadMode implements Labelled {
    RANDOM("随机二进制", "按载荷子种子，为每个信号块重新生成 V/R 二进制串。"),
    MANUAL("手动二进制", "输入 0/1 位串或十六进制；字段与位长随链路与剖面变化。");

    private final String label;
    private final String description;

    PayloadMode(String label, String description) {
        this.label = label;
        this.description = description;
    }

    @Override
    public String getLabel() {
        return label;
    }

    @Override
    public String getDescription() {
        return description;
    }
}

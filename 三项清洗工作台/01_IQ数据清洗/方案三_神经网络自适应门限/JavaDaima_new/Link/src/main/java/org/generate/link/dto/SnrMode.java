package org.generate.link.dto;

/** SNR 输入方式：单值或起止步长扫描。 */
public enum SnrMode implements Labelled {
    FIXED("单值", "只生成一个 SNR 文件。"),
    SWEEP("扫描", "按起始值、终止值、步长生成多个独立文件。");

    private final String label;
    private final String description;

    SnrMode(String label, String description) {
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

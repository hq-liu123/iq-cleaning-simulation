package org.generate.link.dto;

/** 前端下拉/单选选项所需的“枚举名 + 中文标签 + 说明”。 */
public interface Labelled {

    String name();

    String getLabel();

    String getDescription();
}

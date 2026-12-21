package org.generate.link.experiment;

import tools.jackson.databind.ObjectMapper;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 把一次渲染实际使用的调度表序列化成 {@code xxx.schedule.json}。
 *
 * <p>输入就是 {@link Link16#artifacts} 交给渲染器的那份 {@link Link16Schedule.Plan}，
 * 这里只做格式化，不重新抽随机数、不读 IQ、不从时频图反推标签，因此文件里的每一行都能
 * 对应回 IQ 的采样区间。</p>
 *
 * <p>事件范围表示整个突发窗口（含窗口内的脉冲间隙）：{@code startSample} 含、
 * {@code endSample} 不含。空闲时隙不出现在 {@code events} 里，由 MAT 的 {@code labels=0}
 * 表达。</p>
 */
public final class Link16ScheduleJson {

    public static final String SUFFIX = ".schedule.json";
    public static final int SCHEMA_VERSION = 1;

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private Link16ScheduleJson() {
    }

    /**
     * @param matFileName      与这份调度配对的 MAT 文件名
     * @param layout           当前采样率与封装下的时隙布局
     * @param schedule         渲染器实际使用的调度表
     * @param configuredNodes  配置的节点数（≤4）
     */
    public static byte[] write(String matFileName, Link16.Layout layout,
                               Link16Schedule.Plan schedule, int configuredNodes) {
        Map<String, Object> root = new LinkedHashMap<>();
        root.put("schemaVersion", SCHEMA_VERSION);
        root.put("link", Link16.CODE);
        root.put("matFile", matFileName);
        root.put("sampleRateHz", layout.sampleRate());
        root.put("blockSamples", layout.blockSamples());
        root.put("slotCount", schedule.slots().size());
        root.put("totalSamples", (long) schedule.slots().size() * layout.blockSamples());
        root.put("configuredNodes", configuredNodes);
        root.put("activeNodes", activeNodes(schedule));
        root.put("indexBase", 0);
        root.put("rangeConvention", "编号从 0 开始；startSample 含、endSample 不含；时间单位为采样点");

        List<Map<String, Object>> events = new ArrayList<>(schedule.events().size());
        for (Link16Schedule.Event event : schedule.events()) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("eventId", event.id());
            row.put("slotId", event.slotId());
            row.put("node", event.node());
            row.put("channel", event.channel());
            row.put("centerOffsetHz", Link16.channelOffsetHz(layout.sampleRate(), event.channel()));
            row.put("startSample", event.startSample());
            row.put("endSample", event.endSample());
            events.add(row);
        }
        root.put("events", events);

        return MAPPER.writerWithDefaultPrettyPrinter().writeValueAsBytes(root);
    }

    /** 实际参与发射的节点数：只数 events 里出现过的节点，不数配置值。 */
    private static int activeNodes(Link16Schedule.Plan schedule) {
        Set<Integer> nodes = new LinkedHashSet<>();
        for (Link16Schedule.Event event : schedule.events()) {
            nodes.add(event.node());
        }
        return nodes.size();
    }
}

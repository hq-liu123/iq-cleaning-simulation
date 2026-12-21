package org.generate.link.experiment;

import org.generate.link.service.SeedDeriver;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Link 16 概念性 FH-TDMA 调度：把"时隙"和"频道"从波形渲染里拆出来，先生成调度表，再交给渲染器。
 *
 * <p>时隙网格固定为 7.8125 ms，块号即 {@code slot_id}，时隙边界不随抖动移动；抖动只让事件在
 * 时隙余量内按时隙内的脉冲周期平移，因此事件永远不会跨出所属时隙，也不会互相重叠
 * （每个时隙最多安排一个事件，正好对应 TDMA 的"一个时隙只有一个节点发射"）。</p>
 *
 * <p>频道分配是独立的随机流：同一事件内频道保持不变，相邻事件之间换频；定频时全部落在中心频道。
 * 频道只是基带上的虚构位置，不来自任何真实跳频表。</p>
 *
 * <p>活动时隙由公共的逐块标签决定（{@code labels[k] == 1}），这样"首块噪声、信号块前紧邻空闲块"
 * 的数据集口径与其余链路一致；本类只负责节点、事件窗口与频道。</p>
 */
public final class Link16Schedule {

    /** 节点编号、事件种子、频道、事件偏移各用一条独立随机流，互不干扰。 */
    private static final long DOMAIN_NODE = 0x1603L;
    private static final long DOMAIN_EVENT = 0x1604L;
    private static final long DOMAIN_CHANNEL = 0x1605L;
    private static final long DOMAIN_OFFSET = 0x1606L;

    /** 虚构节点上限：再多也没有教学意义，只会让每节点的时隙表更稀疏。 */
    public static final int MAX_NODES = 4;

    private Link16Schedule() {
    }

    /**
     * 一个时隙的调度结果。
     *
     * <p>{@code guardStartSample} 起到时隙末尾是保护区间（不含信号），
     * {@code active} 对应 ACTIVE / IDLE 两种状态。</p>
     */
    public record Slot(int id, int startSample, int endSample, boolean active, int node,
                       int eventCount, int guardStartSample) {
    }

    /** 一个信号事件：时隙内的连续发射窗口，频道在窗口内不变。 */
    public record Event(int id, int slotId, int node, int startSample, int endSample,
                        int channel, long seed) {
    }

    /** 调度表：逐块标签、时隙表与事件表三者互相对应。 */
    public record Plan(int[] labels, List<Slot> slots, List<Event> events) {
    }

    /**
     * 生成一次仿真的调度表。
     *
     * @param labels   公共标签：{@code 1} 表示该时隙有事件
     * @param layout   当前采样率与封装下的时隙布局
     * @param hopping  是否逐事件换频道
     * @param jitter   是否允许事件在时隙余量内平移
     * @param nodes    虚构节点数（1–{@link #MAX_NODES}）
     * @param fileSeed 文件级种子，保证同参数重跑得到同一张表
     */
    public static Plan build(int[] labels, Link16.Layout layout, boolean hopping, boolean jitter,
                             int nodes, long fileSeed) {
        int nodeTotal = Math.max(1, Math.min(nodes, MAX_NODES));
        int slotSamples = layout.blockSamples();
        int channelTotal = Link16.channelCount(layout.sampleRate());
        int guard = layout.guardSamples();

        List<Slot> slots = new ArrayList<>(labels.length);
        List<Event> events = new ArrayList<>();
        int previousChannel = -1;

        for (int slot = 0; slot < labels.length; slot++) {
            int start = slot * slotSamples;
            int end = start + slotSamples;
            int node = nodeOf(fileSeed, slot, nodeTotal);
            int guardStart = end - guard;

            if (labels[slot] != 1) {
                slots.add(new Slot(slot, start, end, false, node, 0, guardStart));
                continue;
            }

            int eventId = events.size();
            long seed = SeedDeriver.derive(fileSeed, DOMAIN_EVENT, slot);
            int channel = channel(seed, channelTotal, hopping, previousChannel);
            previousChannel = channel;

            int eventStart = start + (jitter ? offset(seed, layout) : 0);
            int eventEnd = eventStart + layout.trainSamples();
            if (eventEnd > guardStart) {
                throw new IllegalStateException("事件 " + eventId + " 超出时隙 " + slot
                        + " 的可用区间（" + (eventEnd - start) + " > " + (guardStart - start) + " 采样点）");
            }
            events.add(new Event(eventId, slot, node, eventStart, eventEnd, channel, seed));
            slots.add(new Slot(slot, start, end, true, node, 1, guardStart));
        }
        return new Plan(labels.clone(), List.copyOf(slots), List.copyOf(events));
    }

    /** 事件偏移按时隙余量量化到脉冲周期，既是"小幅扰动"，也保证窗口整体留在时隙内。 */
    private static int offset(long seed, Link16.Layout layout) {
        int margin = layout.jitterMaxSamples();
        int quantum = layout.periodSamples();
        if (margin <= 0 || quantum <= 0) {
            return 0;
        }
        int steps = margin / quantum + 1;
        int offset = quantum * new Random(SeedDeriver.derive(seed, DOMAIN_OFFSET, 0)).nextInt(steps);
        return Math.min(offset, margin);
    }

    /** 每个时隙的节点编号来自独立随机流，等价于一张按种子生成的虚构时隙分配表。 */
    private static int nodeOf(long fileSeed, int slot, int nodes) {
        return new Random(SeedDeriver.derive(fileSeed, DOMAIN_NODE, slot)).nextInt(nodes);
    }

    /** 定频时落在中心频道；跳频时抽一个频道，并避免与上一个事件相同。 */
    private static int channel(long seed, int total, boolean hopping, int previous) {
        if (!hopping) {
            return total / 2;
        }
        int draw = new Random(SeedDeriver.derive(seed, DOMAIN_CHANNEL, 0)).nextInt(total);
        return draw == previous ? (draw + 1) % total : draw;
    }
}

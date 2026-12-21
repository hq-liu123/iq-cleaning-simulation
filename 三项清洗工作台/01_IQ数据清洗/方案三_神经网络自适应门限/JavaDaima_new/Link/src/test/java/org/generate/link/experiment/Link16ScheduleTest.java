package org.generate.link.experiment;

import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** 时隙调度与抽象频道调度的表级不变量：不渲染波形，只看调度结果。 */
class Link16ScheduleTest {

    private static final int FS = 10_000_000;
    private static final Map<String, Object> STD_DP =
            Map.of("packing", "std_dp", "hopping", "hop", "jitter", "on");

    private static Link16Schedule.Plan plan(int[] labels, boolean hopping, boolean jitter, int nodes,
                                            long seed) {
        Link16.Layout layout = Link16.layout(FS, STD_DP);
        return Link16Schedule.build(labels, layout, hopping, jitter, nodes, seed);
    }

    /** 与 BlockAllocator 的口径一致：首块噪声、信号块前必空闲、信号不超过一半。 */
    private static int[] labels(int blocks) {
        int[] labels = new int[blocks];
        for (int block = 1; block < blocks; block += 2) {
            labels[block] = 1;
        }
        return labels;
    }

    @Test
    void slotsTileTheWholeBufferOnAFixedGrid() {
        Link16.Layout layout = Link16.layout(FS, STD_DP);
        int blocks = 8;
        Link16Schedule.Plan plan = plan(labels(blocks), true, true, 3, 42L);

        assertThat(plan.slots()).hasSize(blocks);
        for (int slot = 0; slot < blocks; slot++) {
            Link16Schedule.Slot row = plan.slots().get(slot);
            assertThat(row.id()).isEqualTo(slot);
            assertThat(row.startSample()).isEqualTo(slot * layout.blockSamples());
            assertThat(row.endSample()).isEqualTo((slot + 1) * layout.blockSamples());
            assertThat(row.guardStartSample()).isEqualTo(row.endSample() - layout.guardSamples());
            assertThat(row.active()).isEqualTo(labels(blocks)[slot] == 1);
            assertThat(row.eventCount()).isEqualTo(row.active() ? 1 : 0);
        }
    }

    @Test
    void everyEventStaysInsideItsOwnSlotAndBeforeTheGuard() {
        Link16.Layout layout = Link16.layout(FS, STD_DP);
        Link16Schedule.Plan plan = plan(labels(12), true, true, 3, 7L);

        assertThat(plan.events()).hasSize(6);
        for (Link16Schedule.Event event : plan.events()) {
            Link16Schedule.Slot slot = plan.slots().get(event.slotId());
            assertThat(slot.active()).isTrue();
            assertThat(event.startSample()).isGreaterThanOrEqualTo(slot.startSample());
            assertThat(event.endSample()).isLessThanOrEqualTo(slot.guardStartSample());
            assertThat(event.endSample() - event.startSample()).isEqualTo(layout.trainSamples());
        }
    }

    @Test
    void jitterMovesTheEventByWholePulsePeriodsInsideTheMargin() {
        Link16.Layout layout = Link16.layout(FS, STD_DP);
        Link16Schedule.Plan plan = plan(labels(12), true, true, 3, 11L);

        boolean shifted = false;
        for (Link16Schedule.Event event : plan.events()) {
            int offset = event.startSample() - event.slotId() * layout.blockSamples();
            assertThat(offset).isBetween(0, layout.jitterMaxSamples());
            assertThat(offset % layout.periodSamples()).isZero();
            shifted |= offset > 0;
        }
        assertThat(shifted).as("至少一个事件应按时隙余量偏移").isTrue();
    }

    @Test
    void jitterCanBeSwitchedOff() {
        Link16Schedule.Plan plan = plan(labels(6), true, false, 3, 11L);
        for (Link16Schedule.Event event : plan.events()) {
            assertThat(event.startSample()).isEqualTo(event.slotId() * 78_125);
        }
    }

    @Test
    void hoppingChangesChannelBetweenEventsAndFixedKeepsTheCentre() {
        Link16Schedule.Plan hopping = plan(labels(40), true, true, 3, 20261203L);
        List<Link16Schedule.Event> events = hopping.events();
        assertThat(events).hasSize(20);
        for (int i = 1; i < events.size(); i++) {
            assertThat(events.get(i).channel())
                    .as("相邻事件应换频道")
                    .isNotEqualTo(events.get(i - 1).channel());
            assertThat(events.get(i).channel()).isBetween(0, 4);
        }

        Link16Schedule.Plan fixed = plan(labels(40), false, true, 3, 20261203L);
        assertThat(fixed.events()).extracting(Link16Schedule.Event::channel)
                .containsOnly(Link16.channelCount(FS) / 2);
    }

    @Test
    void nodesAreNumberedInsideTheRequestedRange() {
        for (int nodes = 1; nodes <= Link16Schedule.MAX_NODES; nodes++) {
            int total = nodes;
            Link16Schedule.Plan plan = plan(labels(24), true, true, total, 5L);
            assertThat(plan.slots()).extracting(Link16Schedule.Slot::node)
                    .allSatisfy(node -> assertThat(node).isBetween(0, total - 1));
            assertThat(plan.events()).extracting(Link16Schedule.Event::node)
                    .allSatisfy(node -> assertThat(node).isBetween(0, total - 1));
        }
    }

    @Test
    void labelsAreEchoedAndEachActiveSlotHasExactlyOneEvent() {
        int[] input = labels(16);
        Link16Schedule.Plan plan = plan(input, true, true, 3, 3L);

        assertThat(plan.labels()).containsExactly(input);
        for (Link16Schedule.Slot slot : plan.slots()) {
            long events = plan.events().stream().filter(event -> event.slotId() == slot.id()).count();
            assertThat(events).isEqualTo(slot.eventCount());
        }
    }

    @Test
    void schedulingIsReproducibleForTheSameSeed() {
        Link16Schedule.Plan first = plan(labels(20), true, true, 3, 99L);
        Link16Schedule.Plan second = plan(labels(20), true, true, 3, 99L);

        assertThat(second.events()).isEqualTo(first.events());
        assertThat(second.slots()).isEqualTo(first.slots());

        Link16Schedule.Plan other = plan(labels(20), true, true, 3, 100L);
        assertThat(other.events()).isNotEqualTo(first.events());
    }
}

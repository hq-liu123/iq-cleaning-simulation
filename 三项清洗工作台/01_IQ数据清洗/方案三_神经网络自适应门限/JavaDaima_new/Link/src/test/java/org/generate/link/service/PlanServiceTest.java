package org.generate.link.service;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.experiment.Link4A;
import org.generate.link.experiment.LinkRegistry;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class PlanServiceTest {

    private static final int RATE = 48_000;
    private static final double WAIT_MS = 3.5;

    private final PlanService service = new PlanService(new LinkRegistry(List.of(new Link4A())));

    private PlanResponse plan(int sampleRate, double durationMs, double waitMs) {
        return service.plan(Link4A.CODE, new PlanRequest(sampleRate, durationMs, Map.of("waitMs", waitMs)));
    }

    @Test
    void defaultRateFillsFullPeriod() {
        PlanResponse plan = plan(RATE, 600.0, WAIT_MS);

        assertThat(plan.valid()).isTrue();
        assertThat(plan.link()).isEqualTo("link4a");
        assertThat(plan.blockMs()).isEqualTo(30.0);
        assertThat(plan.blocks()).isEqualTo(20);
        assertThat(plan.totalSamples()).isEqualTo(28_800L);
        assertThat(plan.seconds()).isEqualTo(0.6);
        assertThat(plan.segments()).hasSize(5);
        assertThat(plan.segments().get(0).label()).isEqualTo("V 突发");
        assertThat(plan.segments().get(0).samples()).isEqualTo(576);
        assertThat(plan.segments().get(1).samples()).isEqualTo(168);
        assertThat(plan.segments().get(3).samples()).isEqualTo(264);
    }

    @Test
    void customRateScalesSamplesButNotBits() {
        PlanResponse plan = plan(96_000, 300.0, WAIT_MS);

        assertThat(plan.valid()).isTrue();
        assertThat(plan.blocks()).isEqualTo(10);
        assertThat(plan.totalSamples()).isEqualTo(28_800L);
        assertThat(plan.segments().get(0).samples()).isEqualTo(1152);
        assertThat(plan.segments().get(2).samples()).isEqualTo(864);
    }

    @Test
    void maxWaitLeavesNoTail() {
        PlanResponse plan = plan(RATE, 60.0, 9.0);

        assertThat(plan.valid()).isTrue();
        assertThat(plan.segments().get(3).samples()).isZero();
    }

    @Test
    void waitOutsideWindowIsRejected() {
        assertThat(plan(RATE, 60.0, 9.1).valid()).isFalse();
        assertThat(plan(RATE, 60.0, -0.1).valid()).isFalse();
    }

    @Test
    void sampleRateMustBeMultipleOfStep() {
        PlanResponse plan = plan(44_100, 60.0, 0);

        assertThat(plan.valid()).isFalse();
        assertThat(plan.message()).contains("2000 Hz");
    }

    @Test
    void sampleRateMustStayInRange() {
        assertThat(plan(8_000, 60.0, 0).valid()).isFalse();
        assertThat(plan(200_000, 60.0, 0).valid()).isFalse();
        assertThat(plan(16_000, 60.0, 0).valid()).isTrue();
        assertThat(plan(192_000, 60.0, 0).valid()).isTrue();
    }

    @Test
    void positiveDurationsRoundWithoutProfileCap() {
        assertThat(plan(RATE, 59.9, 0).blocks()).isEqualTo(2);
        assertThat(plan(RATE, 60.0, 0).blocks()).isEqualTo(2);
        assertThat(plan(RATE, 9990.0, 0).blocks()).isEqualTo(333);

        PlanResponse tooLong = plan(RATE, 12_000.0, 0);
        assertThat(tooLong.valid()).isTrue();
        assertThat(tooLong.blocks()).isEqualTo(400);
    }

    @Test
    void durationSnapsToNearestWholePeriod() {
        assertThat(plan(RATE, 614.0, 0).blocks()).isEqualTo(20);
        assertThat(plan(RATE, 615.0, 0).blocks()).isEqualTo(21);

        PlanResponse plan = plan(RATE, 620.0, 0);
        assertThat(plan.blocks()).isEqualTo(21);
        assertThat(plan.seconds()).isEqualTo(0.63);
    }

    @Test
    void unknownLinkIsRejected() {
        assertThatThrownBy(() -> service.plan("link99", new PlanRequest(RATE, 600.0, Map.of())))
                .hasMessageContaining("未知链路");
    }
}

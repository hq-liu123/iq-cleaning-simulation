package org.generate.link.service;

import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

class BlockAllocatorTest {

    @Test
    void allocationAlwaysHasBackgroundBeforeEverySignal() {
        for (int blocks = 2; blocks <= 80; blocks++) {
            for (long seed = 0; seed < 200; seed++) {
                BlockAllocator.Allocation allocation = BlockAllocator.allocate(blocks, seed);
                int[] labels = allocation.labels();

                assertThat(labels).hasSize(blocks);
                assertThat(labels[0]).isZero();
                assertThat(allocation.signalCount()).isGreaterThanOrEqualTo(1);

                int signals = 0;
                for (int i = 0; i < labels.length; i++) {
                    assertThat(labels[i]).isBetween(0, 1);
                    if (labels[i] == 1) {
                        signals++;
                        assertThat(i).isGreaterThan(0);
                        assertThat(labels[i - 1]).as("block before signal must be background").isZero();
                    }
                }
                assertThat(signals).isEqualTo(allocation.signalCount());
            }
        }
    }

    @Test
    void twoBlocksAreBackgroundThenSignal() {
        BlockAllocator.Allocation allocation = BlockAllocator.allocate(2, 42L);
        assertThat(allocation.labels()).containsExactly(0, 1);
    }

    @Test
    void signalCountVariesBySeed() {
        Set<Integer> counts = new HashSet<>();
        for (long seed = 0; seed < 100; seed++) {
            counts.add(BlockAllocator.allocate(40, seed).signalCount());
        }
        assertThat(counts.size()).isGreaterThan(1);
    }
}

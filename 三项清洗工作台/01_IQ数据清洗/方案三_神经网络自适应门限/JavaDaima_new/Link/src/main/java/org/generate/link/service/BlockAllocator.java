package org.generate.link.service;

import java.util.Random;

/**
 * 按种子分配“仅背景块(0)”与“信号块(1)”。
 *
 * <p>构造方式保证：至少 1 个信号；每个信号块之前紧邻一个仅背景块（因此首块必为 0）；
 * 信号数量与位置随机；允许尾部剩余块保持为背景。实现上把 k 个 [0,1] 对和
 * n-2k 个额外背景块随机分配到 k+1 个间隙中。</p>
 */
public final class BlockAllocator {

    private BlockAllocator() {
    }

    public record Allocation(int[] labels, int signalCount) {
    }

    public static Allocation allocate(int blockCount, long seed) {
        if (blockCount < 2) {
            throw new IllegalArgumentException("blockCount must be >= 2");
        }
        Random random = new Random(seed);
        int maxSignals = blockCount / 2;
        int signalCount = 1 + random.nextInt(maxSignals);
        int extraBackground = blockCount - 2 * signalCount;

        int[] gaps = new int[signalCount + 1];
        for (int i = 0; i < extraBackground; i++) {
            gaps[random.nextInt(gaps.length)]++;
        }

        int[] labels = new int[blockCount];
        int position = 0;
        for (int gap = 0; gap <= signalCount; gap++) {
            for (int i = 0; i < gaps[gap]; i++) {
                labels[position++] = 0;
            }
            if (gap < signalCount) {
                labels[position++] = 0; // 信号之前的仅背景块
                labels[position++] = 1;
            }
        }
        if (position != blockCount) {
            throw new IllegalStateException("block allocation mismatch: " + position + " != " + blockCount);
        }
        return new Allocation(labels, signalCount);
    }
}

package org.generate.link.service;

/**
 * 确定性种子派生（SplitMix64 变体）。
 *
 * <p>同一主种子、领域和序号总是得到同一子种子；不同领域（文件/分配/噪声/载荷）
 * 互相独立，从而保证“噪声与载荷使用独立子种子”“不同 SNR 文件使用可复现子流”。</p>
 */
public final class SeedDeriver {

    private static final long GOLDEN = 0x9E3779B97F4A7C15L;

    private SeedDeriver() {
    }

    public static long mix(long value) {
        long z = value + GOLDEN;
        z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
        z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
        return z ^ (z >>> 31);
    }

    public static long derive(long seed, long domain, long index) {
        return mix(seed ^ mix(domain + GOLDEN * (index + 1)));
    }
}

package org.generate.link.dto;

import java.util.ArrayList;
import java.util.List;

/**
 * 规划结果：块长固定为一次突发，块数由时长反推，采样点与总时长由采样率推算。
 * valid=false 时 message 说明原因，其余字段为 0。
 */
public record PlanResponse(
        boolean valid,
        String message,
        String link,

        int sampleRate,
        double durationMs,
        double blockMs,
        int blocks,
        long totalSamples,
        double seconds,

        List<Segment> segments,
        List<PayloadField> payloadFields
) {

    /** 结构表的一行：段名、时长、采样点。 */
    public record Segment(String label, double ms, long samples) {

        /** 由采样点与采样率换算毫秒，链路不必自己再调 {@link PlanResponse#ms}。 */
        public static Segment of(String label, int samples, int sampleRate) {
            return new Segment(label, PlanResponse.ms(samples, sampleRate), samples);
        }
    }

    public static PlanResponse invalid(String link, String message) {
        return new PlanResponse(false, message, link, 0, 0, 0, 0, 0, 0, List.of(), List.of());
    }

    public static PlanResponse of(String link, int sampleRate, double durationMs,
                                  int blockSamples, int blocks, List<Segment> segments,
                                  List<PayloadField> payloadFields) {
        double blockMs = Math.round(blockSamples * 1000.0 / sampleRate * 10_000.0) / 10_000.0;
        long totalSamples = (long) blocks * blockSamples;
        return new PlanResponse(true, null, link, sampleRate, round3(durationMs), blockMs, blocks,
                totalSamples, totalSamples / (double) sampleRate, segments, payloadFields);
    }

    /** 采样点换算毫秒，保留 4 位小数（Link 16 的时隙为 7.8125 ms）。 */
    public static double ms(int samples, int sampleRate) {
        return Math.round(samples * 1000.0 / sampleRate * 10_000.0) / 10_000.0;
    }

    /**
     * 结构表末尾统一补“信号周期”一行，保证各段采样点合计等于块长。
     *
     * @param blockSamples 一块的采样点数（每行的合计）
     */
    public static List<Segment> withPeriod(List<Segment> segments, int sampleRate, int blockSamples) {
        List<Segment> rows = new ArrayList<>(segments.size() + 1);
        rows.addAll(segments);
        rows.add(Segment.of("信号周期", blockSamples, sampleRate));
        return List.copyOf(rows);
    }

    private static double round3(double value) {
        return Math.round(value * 1000.0) / 1000.0;
    }
}

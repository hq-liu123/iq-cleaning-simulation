package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.Labelled;
import org.generate.link.dto.Option;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.SnrMode;
import org.generate.link.repo.StorageInfo;

import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 组织 {@link ConfigResponse}，让各链路只写自己不同的部分。
 *
 * <p>链路标识与 SNR/路径等公共口径统一从这里取 {@link SimLimits}，
 * 采样率与时长字段用本类的小工厂，避免每条链路各写一遍 13 个参数的 {@link FieldSpec}。</p>
 */
public final class ConfigFactory {

    private ConfigFactory() {
    }

    public static ConfigResponse build(String code, String name, String experimentName,
                                       String channelNote,
                                       FieldSpec sampleRate, FieldSpec duration, List<FieldSpec> fields,
                                       List<PayloadField> payloadFields,
                                       StorageInfo storage) {
        List<PayloadField> payloads = payloadFields == null ? List.of() : List.copyOf(payloadFields);
        return new ConfigResponse(
                code, name, experimentName, channelNote,
                sampleRate, duration, fields,
                !payloads.isEmpty(), payloads,
                options(SnrMode.values()),
                options(PayloadMode.values()),
                SimLimits.SNR_MIN_DB,
                SimLimits.SNR_MAX_DB,
                SimLimits.MIN_SNR_STEP_DB,
                SimLimits.MAX_SCAN_POINTS,
                SimLimits.DEFAULT_OUTPUT_PATH,
                storage.backend(),
                storage.location());
    }

    /** 采样率数值输入：可手工输入，后端按链路允许的档位校验。 */
    public static FieldSpec sampleRateNumber(int defaultRate, int min, int max, int step, String hint) {
        return new FieldSpec("sampleRate", "采样率", "Hz", hint, FieldSpec.Type.NUMBER,
                (double) defaultRate, null, (double) min, (double) max, (double) step, 0, null, null);
    }

    /** 用户按秒输入目标时长，后端按完整块生成；hint 说明“一块”是什么。 */
    public static FieldSpec durationSeconds(double defaultValue, double step, String hint) {
        return new FieldSpec("duration", "时长", "s", hint, FieldSpec.Type.NUMBER,
                defaultValue, null, null, null, step, 7, null, null);
    }

    /**
     * 采样率列表的展示文案，例如 {@code "12 / 24 / 48 kHz"}、{@code "10 / 20 MHz"}。
     *
     * <p>提示与校验消息都从这里取，避免列表改了文案没跟上。</p>
     */
    public static String rateText(List<Integer> rates) {
        if (rates.isEmpty()) {
            return "";
        }
        int divisor = rates.get(0) % 1_000_000 == 0 ? 1_000_000 : 1_000;
        String unit = divisor == 1_000_000 ? " MHz" : " kHz";
        return rates.stream()
                .map(rate -> String.valueOf(rate / divisor))
                .collect(Collectors.joining(" / ")) + unit;
    }

    private static List<Option> options(Labelled[] values) {
        return Arrays.stream(values)
                .map(value -> new Option(value.name(), value.getLabel(), value.getDescription()))
                .toList();
    }
}

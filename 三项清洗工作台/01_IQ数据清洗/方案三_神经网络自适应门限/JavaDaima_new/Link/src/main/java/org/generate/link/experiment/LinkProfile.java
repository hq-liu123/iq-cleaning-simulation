package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.repo.StorageInfo;
import org.generate.link.service.PayloadPlanner;
import org.generate.link.service.SeedDeriver;

import java.util.List;
import java.util.Map;

/**
 * 一条链路的完整剖面：常量、配置描述、规划与波形渲染。
 *
 * <p>公共流水线（批次目录、SNR 列表、逐块载荷/相位种子、整段连续 AWGN、MAT 公共变量、
 * 文件登记）由 {@code SimulationService} 负责；链路只实现"一次突发长什么样"。</p>
 *
 * <p>输出文件的标签口径由 {@link SimLimits#LABEL_CONVENTION} 统一规定：
 * 每条链路都只写采样率、每块信号周期、信噪比与逐块 0/1 标签，不写链路私有语义。</p>
 */
public abstract class LinkProfile {

    /** 时长非法时统一用这句提示，各链路的口径保持一致。 */
    private static final String DURATION_MESSAGE = "时长须为正的有限秒数，块数须能用整数表示";

    public abstract String code();

    /** 导航顺序：数值小的排前面。 */
    public int order() {
        return 100;
    }

    public abstract String name();

    public abstract String experimentName();

    /** 信道说明：默认只有 AWGN 口径，链路可追加自己的波形说明。 */
    public String channelNote() {
        return SimLimits.CHANNEL_NOTE;
    }

    /** 当前选项下的手动数据字段；空列表表示该链路（或该剖面）不发送自定义数据。 */
    public List<PayloadField> payloadFields(Map<String, Object> options) {
        return List.of();
    }

    public abstract ConfigResponse config(StorageInfo storage);

    /** 规划入口：链路只写“合法输入下怎么规划”，非法输入在这里统一转成带消息的结果。 */
    public final PlanResponse plan(PlanRequest request) {
        try {
            return planValid(request);
        } catch (IllegalArgumentException e) {
            return PlanResponse.invalid(code(), e.getMessage());
        }
    }

    /** 合法输入下的规划；布局或选项非法时抛 IllegalArgumentException，消息可直接展示。 */
    protected abstract PlanResponse planValid(PlanRequest request);

    /** 每个文件一个渲染器：只负责把信号块画进缓冲区。 */
    public abstract Renderer renderer(PlanResponse plan, Map<String, Object> options,
                                      long fileSeed, int[] labels,
                                      String payloadV, String payloadR);

    /**
     * 一个文件需要的全部产物：渲染器，以及与 MAT 同目录、同主名的附带文件。
     *
     * <p>附带文件必须和渲染使用**同一份**调度结果，不能在导出阶段重新抽随机数，
     * 否则标签会和 IQ 对不上。</p>
     */
    public record Artifacts(Renderer renderer, List<Sidecar> sidecars) {

        public static Artifacts of(Renderer renderer) {
            return new Artifacts(renderer, List.of());
        }
    }

    /**
     * 与 MAT 同主名的附带文件：{@code xxx.mat} 对应 {@code xxx + suffix}。
     *
     * @param suffix  文件名后缀，含前导点，例如 {@code .schedule.json}
     * @param content 已序列化好的字节，由链路用自己的调度结果生成
     */
    public record Sidecar(String suffix, byte[] content) {
    }

    /**
     * 默认只有渲染器；需要附带标签文件的链路覆盖本方法，并用同一份调度结果生成两者。
     *
     * @param fileName 本文件的 MAT 文件名，附带文件要记下它以便与 IQ 配对
     */
    public Artifacts artifacts(PlanResponse plan, Map<String, Object> options, long fileSeed,
                               int[] labels, String payloadV, String payloadR, String fileName) {
        return Artifacts.of(renderer(plan, options, fileSeed, labels, payloadV, payloadR));
    }

    /**
     * 由链路自己的标识与公共口径组装配置，链路只需给出采样率、时长、私有字段与载荷字段。
     *
     * @see ConfigFactory
     */
    protected final ConfigResponse config(StorageInfo storage, FieldSpec sampleRate, FieldSpec duration,
                                          List<FieldSpec> fields, List<PayloadField> payloadFields) {
        return ConfigFactory.build(code(), name(), experimentName(), channelNote(),
                sampleRate, duration, fields, payloadFields, storage);
    }

    /**
     * 逐块载荷：手动模式所有信号块复用同一份，随机模式按“块索引 + 域”派生子种子；
     * 噪声块保持 null，渲染器据此跳过。
     *
     * @param domain 随机载荷的子种子域，各链路用自己的常量，互不相关
     */
    protected static String[] blockPayloads(int[] labels, long fileSeed, long domain, int bits, String manual) {
        String[] payloads = new String[labels.length];
        for (int block = 0; block < labels.length; block++) {
            if (labels[block] != 1) {
                continue;
            }
            payloads[block] = manual != null ? manual
                    : PayloadPlanner.randomBits(SeedDeriver.derive(fileSeed, domain, block), bits);
        }
        return payloads;
    }

    /**
     * 时长 → 块数：块长固定为一次突发，块数四舍五入且至少 2 块。
     *
     * <p>非法时长抛 IllegalArgumentException，消息与采样率、选项校验一样可直接展示，
     * 由各链路的 {@code plan()} 统一转成 {@link PlanResponse#invalid}。</p>
     */
    protected static int blockCount(double durationMs, double blockMs) {
        if (!Double.isFinite(durationMs) || durationMs <= 0) {
            throw new IllegalArgumentException(DURATION_MESSAGE);
        }
        long rounded = Math.round(durationMs / blockMs);
        if (rounded > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(DURATION_MESSAGE);
        }
        return (int) Math.max(2L, rounded);
    }

    public interface Renderer {

        /** 渲染一个信号块到 [offset, offset + blockSamples)；amplitude 为目标 RMS。 */
        void render(double[] real, double[] imaginary, int offset, int blockIndex, double amplitude);
    }
}

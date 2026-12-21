package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.PlanResponse.Segment;
import org.generate.link.repo.StorageInfo;
import org.springframework.stereotype.Component;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.generate.link.experiment.Signals.TWO_PI;

/**
 * Link 16 概念性 FH-TDMA 教学仿真：时隙网格固定，事件由独立的时隙调度与抽象频道调度决定。
 *
 * <p>时间结构：一块 = 一个 7.8125 ms 时隙，速度、保护间隔都不随抖动移动。事件是时隙内的
 * 一段连续发射窗口（相同步 + 精同步 + 报头 + 数据），起点可在时隙余量内按脉冲周期平移，
 * 因此事件不会跨出时隙，每个时隙最多一个事件（TDMA 的"一时隙一节点"）。</p>
 *
 * <p>频谱结构：抽象频道是基带上的虚构位置，不来自真实跳频表。20 MHz 采样 5 个频道
 * （偏移 −4/−2/0/+2/+4 MHz，间隔 0.1 fs），10 MHz 采样 3 个（−1/0/+1 MHz），
 * 都保证"频道偏移 + 5 Mcps 主瓣"不越奈奎斯特。频道由 {@link Link16Schedule} 按事件分配，
 * 事件内部保持不变，相邻事件换频；定频时全部落在中心频道。</p>
 *
 * <p>波形本身仍是合成的 CCSK/MSK 脉冲串：相同步 16 个双脉冲字符、精同步 4 个、报头 16 个符号、
 * 数据符号按封装取 2 或 4 个脉冲；每个脉冲 32 片 5 Mcps 码字，脉冲 6.4 µs、周期 13 µs，
 * 两端 0.4 µs 升余弦软开关。同步码型、PN 序列、报头字段与频道表均为合成值。</p>
 *
 * <p>数据链路：75 bit 字 → 15 个 5 bit 符号 → (31,15) RS 编码 → 31 个符号，若干码字按列交织；
 * 报头 35 bit → 7 个符号 → (16,7) 缩短码 → 16 个符号；符号再做 32 片 CCSK
 * （基准序列 {@code 0x7CE90AEC}）与 32 片 PN 扰码，最后 MSK 调制。</p>
 *
 * <p>参考：Kao《Performance analysis of a JTIDS/Link-16-type waveform…》（NPS，2008）第 III 章
 * 给出脉冲时长、同步符号数与 (31,15) RS；FAA UAT 工作组文件给出 258 / 444 个脉冲 = 3.354 / 5.772 ms。
 * 本模型只保留这些公开的"时间预算"和编码结构，跳频与频道分配已改成抽象的 FH-TDMA 调度，
 * 不对应任何真实设备、跳频图案或密钥。</p>
 */
@Component
public class Link16 extends LinkProfile {

    public static final String CODE = "link16";
    public static final String NAME = "Link 16";
    public static final String EXPERIMENT_NAME = "link16-fh-tdma-synthetic";

    /** 时隙与脉冲：7.8125 ms 时隙，5 Mcps，32 片（6.4 µs 脉冲），13 µs 周期。 */
    public static final double SLOT_MS = 7.8125;
    public static final double CHIP_RATE = 5_000_000.0;
    public static final int CHIPS_PER_PULSE = 32;
    public static final double PERIOD_US = 13.0;
    public static final double RAMP_US = 0.4;

    /** 前导：相同步 16 个双脉冲字符，精同步 4 个双脉冲字符。 */
    public static final int SYNC_CHARS = 16;
    public static final int REFINE_CHARS = 4;
    public static final int SYNC_PULSES = SYNC_CHARS * 2;
    public static final int REFINE_PULSES = REFINE_CHARS * 2;

    /** 报头 35 bit → 7 个符号 → (16,7) 码；数据 75 bit 一个字 → 15 个符号 → (31,15) 码。 */
    public static final int BITS_PER_SYMBOL = 5;
    public static final int HEADER_BITS = 35;
    public static final int HEADER_SYMBOLS = ReedSolomon31.HEADER_SYMBOLS;
    public static final int HEADER_PULSES = HEADER_SYMBOLS * 2;
    public static final int WORD_BITS = 75;
    public static final int RS_INFO_SYMBOLS = ReedSolomon31.INFO;
    public static final int RS_CODE_SYMBOLS = ReedSolomon31.SYMBOLS;

    /** 时隙预算：258 个脉冲 = 3.354 ms；300 nmi 单向传播 1.853 ms 为保护间隔。 */
    public static final double GUARD_US = 1_853.0;

    /**
     * 抽象频道：间隔 0.1 fs，20 MHz 采样 5 个（±4 MHz），10 MHz 采样 3 个（±1 MHz）。
     * 频道偏移 + 5 Mcps 主瓣（±3.75 MHz）都不越过奈奎斯特。
     */
    public static final double CHANNEL_SPACING_FRACTION = 0.1;
    public static final int CHANNELS_AT_20_MHZ = 5;
    public static final int CHANNELS_AT_10_MHZ = 3;

    /** 虚构节点数：默认 3 个，最多 4 个。 */
    public static final int DEFAULT_NODES = 3;

    /** JTIDS 公开的 32 片 CCSK 起始序列：01111100111010010000101011101100。 */
    public static final long BASE_CODEWORD = 0x7CE90AECL;
    /** 32 片 PN 扰码：真实 TSEC 序列未公开，这里用固定合成序列占位。 */
    public static final long PN_CHIPS = 0x9E3779B9L;

    /** 合成同步码型（16 个相同步符号、4 个精同步符号的 CCSK 移位量）。 */
    private static final int[] SYNC_SHIFTS = {0, 25, 12, 31, 5, 18, 8, 29, 15, 2, 22, 9, 27, 13, 30, 20};
    private static final int[] REFINE_SHIFTS = {3, 17, 24, 11};

    public static final List<Integer> SAMPLE_RATES = List.of(10_000_000, 20_000_000);
    /** 默认取 20 MHz：5 个抽象频道，脉冲 4 片/码片，接近公开波形的主用采样档。 */
    public static final int DEFAULT_SAMPLE_RATE = 20_000_000;

    /** 数据封装：字（75 bit）× 每符号脉冲数。 */
    public static final String PACK_STD_DP = "std_dp";
    public static final String PACK_P2SP = "p2sp";
    public static final String PACK_P2DP = "p2dp";
    public static final String PACK_P4SP = "p4sp";
    public static final String DEFAULT_PACK = PACK_STD_DP;

    /** 频道调度：hop = 逐事件换频道（默认），fixed = 全部落在中心频道。 */
    public static final String HOP_ON = "hop";
    public static final String HOP_FIXED = "fixed";

    /** 事件抖动：on = 事件起点在时隙余量内平移，off = 事件贴着时隙起点。 */
    public static final String JITTER_ON = "on";
    public static final String JITTER_OFF = "off";

    private static final long DOMAIN_PAYLOAD = 0x1601L;

    @Override
    public String code() {
        return CODE;
    }

    @Override
    public int order() {
        return 40;
    }

    @Override
    public String name() {
        return NAME;
    }

    @Override
    public String experimentName() {
        return EXPERIMENT_NAME;
    }

    @Override
    public String channelNote() {
        return SimLimits.CHANNEL_NOTE
                + "时隙网格固定 7.8125 ms：抖动 + 相同步 416 µs + 精同步 104 µs + 报头 416 µs"
                + " + 数据 2418 µs（258 脉冲封装）/ 4836 µs（444 脉冲封装） + 1853 µs 保护间隔；"
                + "抖动只让事件在时隙余量内按脉冲周期平移，事件不跨时隙。"
                + "每个事件独立分配一个抽象频道（20 MHz 5 个、10 MHz 3 个，间隔 0.1 fs），"
                + "事件内部频道不变、相邻事件换频；频道只是基带表示的虚构位置，不是真实射频频率。";
    }

    @Override
    public List<PayloadField> payloadFields(Map<String, Object> options) {
        return List.of(PayloadField.v("报文数据", packing(options).words() * WORD_BITS));
    }

    @Override
    public ConfigResponse config(StorageInfo storage) {
        return config(storage,
                ConfigFactory.sampleRateNumber(DEFAULT_SAMPLE_RATE, 10_000_000, 20_000_000, 10_000_000,
                        "可手工输入；默认 20 MHz；支持 10 / 20 MHz（5 Mcps 片速率至少需 10 MHz）；"
                                + "20 MHz 为 5 个抽象频道，10 MHz 缩到 3 个"),
                ConfigFactory.durationSeconds(4 * SLOT_MS / 1000.0, SLOT_MS / 1000.0,
                        "一块 = 一个 7.8125 ms 时隙；按整块取整，最少 2 个时隙（默认 4 个）"),
                List.of(
                        FieldSpec.select("hopping", "跳频", "每个事件独立分配一个抽象频道，事件内部保持不变",
                                HOP_ON, List.of(
                                        FieldSpec.FieldOption.of(HOP_ON, "跳频（默认）",
                                                "5 个抽象频道（20 MHz）/ 3 个（10 MHz），相邻事件不同频"),
                                        FieldSpec.FieldOption.of(HOP_FIXED, "定频",
                                                "所有事件使用中心频道（偏移 0）"))),
                        FieldSpec.select("packing", "数据封装", "改变每时隙的字数与每符号脉冲数",
                                DEFAULT_PACK, List.of(
                                        FieldSpec.FieldOption.of(PACK_STD_DP, "STD-DP（3 字，双脉冲）",
                                                "225 bit → 93 符号 ×2，共 258 个脉冲"),
                                        FieldSpec.FieldOption.of(PACK_P2SP, "P2SP（6 字，单脉冲）",
                                                "450 bit → 186 符号 ×1，共 258 个脉冲"),
                                        FieldSpec.FieldOption.of(PACK_P2DP, "P2DP（6 字，双脉冲）",
                                                "450 bit → 186 符号 ×2，共 444 个脉冲"),
                                        FieldSpec.FieldOption.of(PACK_P4SP, "P4SP（12 字，单脉冲）",
                                                "900 bit → 372 符号 ×1，共 444 个脉冲"))),
                        FieldSpec.select("jitter", "时隙抖动", "时隙边界固定；事件起点只在时隙余量内按脉冲周期平移",
                                JITTER_ON, List.of(
                                        FieldSpec.FieldOption.of(JITTER_ON, "开启"),
                                        FieldSpec.FieldOption.of(JITTER_OFF, "关闭"))),
                        FieldSpec.number("nodes", "节点数", "", "虚构节点按时隙轮转，只影响节点编号与时隙分配表",
                                DEFAULT_NODES, 1, Link16Schedule.MAX_NODES, 1)),
                payloadFields(Map.of()));
    }

    @Override
    protected PlanResponse planValid(PlanRequest request) {
        Layout layout = layout(request.sampleRate(), request.options());
        int blocks = blockCount(request.durationMs(), SLOT_MS);

        int fs = layout.sampleRate();
        int period = layout.periodSamples();
        int syncSamples = SYNC_PULSES * period;
        int refineSamples = REFINE_PULSES * period;
        int headerSamples = HEADER_PULSES * period;
        int dataSamples = layout.dataPulses() * period;
        List<Segment> segments = PlanResponse.withPeriod(List.of(
                Segment.of("事件抖动", layout.jitterMaxSamples(), fs),
                Segment.of("同步", syncSamples, fs),
                Segment.of("精同步", refineSamples, fs),
                Segment.of("报头", headerSamples, fs),
                Segment.of("数据", dataSamples, fs),
                Segment.of("保护间隔", layout.guardSamples(), fs)), fs, layout.blockSamples());
        return PlanResponse.of(CODE, fs, request.durationMs(), layout.blockSamples(), blocks, segments,
                payloadFields(request.options()));
    }

    @Override
    public Renderer renderer(PlanResponse plan, Map<String, Object> options, long fileSeed,
                             int[] labels, String payloadV, String payloadR) {
        Layout layout = layout(plan.sampleRate(), options);
        Link16Schedule.Plan schedule = schedule(layout, options, labels, fileSeed);
        return renderer(schedule, layout, labels, fileSeed, payloadV);
    }

    @Override
    public Artifacts artifacts(PlanResponse plan, Map<String, Object> options, long fileSeed,
                               int[] labels, String payloadV, String payloadR, String fileName) {
        Layout layout = layout(plan.sampleRate(), options);
        Link16Schedule.Plan schedule = schedule(layout, options, labels, fileSeed);
        byte[] json = Link16ScheduleJson.write(fileName, layout, schedule, nodes(options));
        return new Artifacts(renderer(schedule, layout, labels, fileSeed, payloadV),
                List.of(new Sidecar(Link16ScheduleJson.SUFFIX, json)));
    }

    /** 调度只算一次：渲染器与 .schedule.json 共用同一份时隙/事件/频道结果。 */
    private static Link16Schedule.Plan schedule(Layout layout, Map<String, Object> options,
                                                int[] labels, long fileSeed) {
        return Link16Schedule.build(labels, layout, hopping(options), jitter(options), nodes(options), fileSeed);
    }

    private static Renderer renderer(Link16Schedule.Plan schedule, Layout layout, int[] labels,
                                     long fileSeed, String payloadV) {
        Map<Integer, Link16Schedule.Event> events = new HashMap<>();
        for (Link16Schedule.Event event : schedule.events()) {
            events.put(event.slotId(), event);
        }

        String[] payloads = blockPayloads(labels, fileSeed, DOMAIN_PAYLOAD, layout.payloadBits(), payloadV);

        return (real, imaginary, offset, blockIndex, amplitude) -> {
            Link16Schedule.Event event = events.get(blockIndex);
            if (event == null) {
                return;
            }
            renderEvent(real, imaginary, offset, event, layout, payloads[blockIndex], amplitude);
        };
    }

    /** 跳频开关：兼容旧的布尔值预设，新界面传 hop / fixed。 */
    private static boolean hopping(Map<String, Object> options) {
        if (options == null) {
            return true;
        }
        Object value = options.get("hopping");
        if (value instanceof Boolean flag) {
            return flag;
        }
        return !HOP_FIXED.equals(String.valueOf(value));
    }

    private static boolean jitter(Map<String, Object> options) {
        return !JITTER_OFF.equals(Options.text(options, "jitter", JITTER_ON));
    }

    private static int nodes(Map<String, Object> options) {
        int nodes = Options.integer(options, "nodes", DEFAULT_NODES);
        return Math.max(1, Math.min(nodes, Link16Schedule.MAX_NODES));
    }

    /** 一个事件：码字序列按事件自己的频道与相位渲染，频道在事件内保持不变。 */
    private static void renderEvent(double[] real, double[] imaginary, int offset,
                                    Link16Schedule.Event event, Layout layout, String payload,
                                    double amplitude) {
        int local = event.startSample() - event.slotId() * layout.blockSamples();
        if (local < 0 || local + layout.trainSamples() > layout.blockSamples()) {
            throw new IllegalStateException("事件 " + event.id() + " 不落在时隙 " + event.slotId() + " 内");
        }

        Random random = new Random(event.seed());
        int[] header = headerSymbols(random);
        int[] data = interleave(dataSymbols(payload, layout), layout.words(), random);
        long[] codewords = codewords(layout, header, data);
        double omega = channelOmega(layout.sampleRate(), event.channel());

        int period = layout.periodSamples();
        int start = offset + local;
        for (int pulse = 0; pulse < codewords.length; pulse++) {
            double phase = random.nextDouble() * TWO_PI;
            renderPulse(real, imaginary, start + pulse * period, codewords[pulse], omega, layout, phase);
        }
        normalizePulses(real, imaginary, start, layout, amplitude);
    }

    /** 逐脉冲码字：前导字符每个发两遍，报头符号各两遍，数据符号按封装取 2 或 4 个脉冲。 */
    private static long[] codewords(Layout layout, int[] header, int[] data) {
        long[] pulses = new long[layout.pulses()];
        int index = 0;
        for (int symbol = 0; symbol < SYNC_CHARS; symbol++) {
            long codeword = scramble(SYNC_SHIFTS[symbol]);
            pulses[index++] = codeword;
            pulses[index++] = codeword;
        }
        for (int symbol = 0; symbol < REFINE_CHARS; symbol++) {
            long codeword = scramble(REFINE_SHIFTS[symbol]);
            pulses[index++] = codeword;
            pulses[index++] = codeword;
        }
        for (int symbol : header) {
            long codeword = scramble(symbol);
            pulses[index++] = codeword;
            pulses[index++] = codeword;
        }
        int perSymbol = layout.pulsesPerSymbol();
        for (int symbol : data) {
            long codeword = scramble(symbol);
            for (int pulse = 0; pulse < perSymbol; pulse++) {
                pulses[index++] = codeword;
            }
        }
        return pulses;
    }

    /** 报头 35 bit：类型 3 bit、P/R 1 bit、源航迹号 15 bit、SDU 序列号 16 bit（合成值）。 */
    private static int[] headerSymbols(Random random) {
        long value = 0b010L
                | ((long) random.nextInt(1 << 15) << 4)
                | ((long) random.nextInt(1 << 16) << 19);
        int[] info = new int[ReedSolomon31.HEADER_INFO];
        for (int symbol = 0; symbol < info.length; symbol++) {
            int shift = HEADER_BITS - BITS_PER_SYMBOL * (symbol + 1);
            info[symbol] = (int) ((value >>> shift) & 0b11111);
        }
        return ReedSolomon31.headerEncode(info);
    }

    /** 载荷位串按 75 bit 一个字切成 15 个符号，逐字做 (31,15) RS 编码。 */
    private static int[] dataSymbols(String payload, Layout layout) {
        int[] symbols = new int[layout.dataSymbols()];
        for (int word = 0; word < layout.words(); word++) {
            int[] info = new int[RS_INFO_SYMBOLS];
            for (int symbol = 0; symbol < RS_INFO_SYMBOLS; symbol++) {
                int value = 0;
                for (int bit = 0; bit < BITS_PER_SYMBOL; bit++) {
                    int index = word * WORD_BITS + symbol * BITS_PER_SYMBOL + bit;
                    value = (value << 1) | (payload.charAt(index) - '0');
                }
                info[symbol] = value;
            }
            int[] codeword = ReedSolomon31.encode(info);
            System.arraycopy(codeword, 0, symbols, word * RS_CODE_SYMBOLS, RS_CODE_SYMBOLS);
        }
        return symbols;
    }

    /** 码字按列读出（行 = 码字），再从伪随机起点循环搬移，模拟 TSEC 交织的伪随机读出。 */
    private static int[] interleave(int[] symbols, int words, Random random) {
        int length = symbols.length;
        int[] transposed = new int[length];
        for (int column = 0; column < RS_CODE_SYMBOLS; column++) {
            for (int word = 0; word < words; word++) {
                transposed[column * words + word] = symbols[word * RS_CODE_SYMBOLS + column];
            }
        }
        int offset = random.nextInt(length);
        int[] result = new int[length];
        for (int i = 0; i < length; i++) {
            result[(i + offset) % length] = transposed[i];
        }
        return result;
    }

    /** 32 片 CCSK 码字：基准序列循环左移 5 bit 符号值，再与 32 片 PN 序列异或。 */
    public static long codeword(int symbol) {
        return scramble(symbol);
    }

    private static long scramble(int symbol) {
        return (rotate(BASE_CODEWORD, symbol) ^ PN_CHIPS) & 0xFFFFFFFFL;
    }

    private static long rotate(long codeword, int shift) {
        int s = ((shift % CHIPS_PER_PULSE) + CHIPS_PER_PULSE) % CHIPS_PER_PULSE;
        if (s == 0) {
            return codeword & 0xFFFFFFFFL;
        }
        return ((codeword << s) | (codeword >>> (CHIPS_PER_PULSE - s))) & 0xFFFFFFFFL;
    }

    /** 抽象频道数：采样率越低，可用的基带偏移越少。 */
    public static int channelCount(int sampleRate) {
        return sampleRate >= 20_000_000 ? CHANNELS_AT_20_MHZ : CHANNELS_AT_10_MHZ;
    }

    /** 频道在基带上的偏移（Hz），中心频道为 0，两侧对称。 */
    public static double channelOffsetHz(int sampleRate, int channel) {
        int total = channelCount(sampleRate);
        int index = Math.min(Math.max(channel, 0), total - 1);
        double spacing = CHANNEL_SPACING_FRACTION * sampleRate;
        return (index - (total - 1) / 2.0) * spacing;
    }

    /** 频道偏移对应的角频率（rad/sample），用于渲染器的 MSK 载波。 */
    public static double channelOmega(int sampleRate, int channel) {
        return TWO_PI * channelOffsetHz(sampleRate, channel) / sampleRate;
    }

    /**
     * 一个 6.4 µs 脉冲：32 片 MSK（每片 ±π/2 相位增量，片速 5 Mchip/s），叠加频道偏移，
     * 两端 0.4 µs 升余弦软开关；脉冲间相位不连续（换频后重新起相位）。
     */
    private static void renderPulse(double[] real, double[] imaginary, int start, long codeword,
                                    double omega, Layout layout, double phase) {
        int chipSamples = layout.chipSamples();
        int pulseSamples = layout.pulseSamples();
        int rampSamples = layout.rampSamples();
        int index = 0;
        for (int chip = 0; chip < CHIPS_PER_PULSE; chip++) {
            boolean one = ((codeword >>> (CHIPS_PER_PULSE - 1 - chip)) & 1L) != 0;
            double step = (one ? Math.PI / 2.0 : -Math.PI / 2.0) / chipSamples + omega;
            for (int sample = 0; sample < chipSamples; sample++, index++) {
                double envelope = ramp(index, pulseSamples, rampSamples);
                real[start + index] = envelope * Math.cos(phase);
                imaginary[start + index] = envelope * Math.sin(phase);
                phase = Signals.wrap(phase + step);
            }
        }
    }

    /** 升余弦软开关包络：两端各 ramp 个采样点。 */
    private static double ramp(int index, int pulseSamples, int rampSamples) {
        if (rampSamples <= 0) {
            return 1.0;
        }
        if (index < rampSamples) {
            return 0.5 * (1.0 - Math.cos(Math.PI * (index + 0.5) / rampSamples));
        }
        int tail = pulseSamples - 1 - index;
        if (tail < rampSamples) {
            return 0.5 * (1.0 - Math.cos(Math.PI * (tail + 0.5) / rampSamples));
        }
        return 1.0;
    }

    /** 只在脉冲内定标，让脉冲期间的 E|s|² 等于 amplitude²（脉冲之间与保护间隔保持 0）。 */
    private static void normalizePulses(double[] real, double[] imaginary, int start, Layout layout,
                                        double amplitude) {
        int period = layout.periodSamples();
        int pulseSamples = layout.pulseSamples();
        double sum = 0.0;
        for (int pulse = 0; pulse < layout.pulses(); pulse++) {
            int pulseStart = start + pulse * period;
            for (int sample = 0; sample < pulseSamples; sample++) {
                sum += real[pulseStart + sample] * real[pulseStart + sample]
                        + imaginary[pulseStart + sample] * imaginary[pulseStart + sample];
            }
        }
        if (sum <= 0.0) {
            return;
        }
        double scale = amplitude / Math.sqrt(sum / ((double) layout.pulses() * pulseSamples));
        if (scale == 1.0) {
            return;
        }
        for (int pulse = 0; pulse < layout.pulses(); pulse++) {
            int pulseStart = start + pulse * layout.periodSamples();
            for (int sample = 0; sample < pulseSamples; sample++) {
                real[pulseStart + sample] *= scale;
                imaginary[pulseStart + sample] *= scale;
            }
        }
    }

    /** 封装格式：每时隙字数与每符号脉冲数总是成对出现，因此用一条映射表达。 */
    private record Packing(int words, int pulsesPerSymbol) {
    }

    private static Packing packing(Map<String, Object> options) {
        String name = Options.text(options, "packing", DEFAULT_PACK);
        return switch (name) {
            case PACK_STD_DP -> new Packing(3, 2);
            case PACK_P2SP -> new Packing(6, 1);
            case PACK_P2DP -> new Packing(6, 2);
            case PACK_P4SP -> new Packing(12, 1);
            default -> throw new IllegalArgumentException(
                    "数据封装只能是 STD-DP/P2SP/P2DP/P4SP（当前 " + name + "）");
        };
    }

    /** 采样率与选项固定后的时隙布局。 */
    public record Layout(int sampleRate, int chipSamples, int pulseSamples, int gapSamples,
                         int periodSamples, int rampSamples, int words, int dataSymbols,
                         int pulsesPerSymbol, int dataPulses, int pulses,
                         int guardSamples, int jitterMaxSamples, int blockSamples) {

        public int payloadBits() {
            return words * WORD_BITS;
        }

        public int trainSamples() {
            return pulses * periodSamples;
        }
    }

    public static Layout layout(int sampleRate, Map<String, Object> options) {
        if (!SAMPLE_RATES.contains(sampleRate)) {
            throw new IllegalArgumentException("采样率只支持 " + ConfigFactory.rateText(SAMPLE_RATES)
                    + "（当前 " + sampleRate + " Hz）");
        }
        Packing packing = packing(options);
        int dataSymbols = packing.words() * RS_CODE_SYMBOLS;
        int dataPulses = dataSymbols * packing.pulsesPerSymbol();
        int pulses = SYNC_PULSES + REFINE_PULSES + HEADER_PULSES + dataPulses;

        int chipSamples = (int) Math.round(sampleRate / CHIP_RATE);                 // 2 或 4
        int pulseSamples = CHIPS_PER_PULSE * chipSamples;                           // 64 或 128
        int periodSamples = (int) Math.round(PERIOD_US * sampleRate / 1_000_000.0); // 130 或 260
        int gapSamples = periodSamples - pulseSamples;                              // 66 或 132
        int rampSamples = (int) Math.round(RAMP_US * sampleRate / 1_000_000.0);     // 4 或 8
        int guardSamples = (int) Math.round(GUARD_US * sampleRate / 1_000_000.0);
        int blockSamples = (int) Math.round(SLOT_MS * sampleRate / 1000.0);         // 78125 或 156250
        int trainSamples = pulses * periodSamples;
        int jitterMaxSamples = blockSamples - trainSamples - guardSamples;
        if (jitterMaxSamples < 0) {
            throw new IllegalArgumentException("数据封装超出时隙容量（" + pulses + " 个脉冲，"
                    + trainSamples + " 采样点）");
        }
        return new Layout(sampleRate, chipSamples, pulseSamples, gapSamples, periodSamples, rampSamples,
                packing.words(), dataSymbols, packing.pulsesPerSymbol(), dataPulses, pulses,
                guardSamples, jitterMaxSamples, blockSamples);
    }
}

package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PayloadField;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.PlanResponse.Segment;
import org.generate.link.repo.StorageInfo;
import org.generate.link.service.SeedDeriver;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.generate.link.experiment.Signals.TWO_PI;

/**
 * Link 22（NILE）合成实验：一块 = 一个媒体编码帧（media code frame）。
 *
 * <p>三个剖面分别对应公开资料里的三种传输方式：</p>
 * <ul>
 *   <li><b>HF 串行单音（hf_ff）</b>：112.5 ms 帧 = 2400 Bd × 270 符号，按 STANAG 4539
 *       Annex D（非跳频 TDMA 串行波形，Link 22 HF FF 即此族）组织为 3 段
 *       “59 个数据符号 + 31 个微探针符号”；数据符号按速率取 QPSK/8PSK/16QAM/64QAM，
 *       基带保留 1800 Hz 副载波位置。</li>
 *   <li><b>HF Link 11 兼容（hf_l11）</b>：Link 22 的 HF FF 波形 1–6 与现役 Link 11 短波电台
 *       兼容（NILE CIG V2.3 第 5 节），因此这一档沿用 Link 11 的 16 音并行 DQPSK：
 *       13.333 ms 一帧、30 bit/帧（24 bit 数据 + 6 bit EDAC），
 *       前导 5 帧 + 相位参考 1 帧 + 数据 12 帧 + 停止 2 帧。</li>
 *   <li><b>UHF 定频/跳频（uhf_ff）</b>：48 ms 帧、3200 Bd、16QAM，每帧 152 个符号；
 *       定频帧 8 个前导符号（独特码 + 帧头）加 144 个数据符号 = 608 bit，
 *       等效 12 667 bit/s；跳频（EPM）帧让出 36 个符号给跳频同步与保护，
 *       只剩 116 个数据符号 = 464 bit，两者都与公开的“网络包大小”一致。</li>
 * </ul>
 *
 * <p>消息层按 {@code LinkSystem-master/Link22/Readme.md} 的链路走：
 * 两条 72 bit 战术消息 → AES-128(CTR) 加密 → CRC-16 → RS(36,21) → 288 bit 码字，
 * 码字首尾相接后按帧容量分片，再做 PN 扰码、符号映射与成形滤波。</p>
 *
 * <p>参考：NILE PMO《Link 22 Customer Information Guide V2.3》（2020，公开分发）
 * 给出四种传输方式、112.5 ms / 48 ms 帧长、160–1824 bit 网络包与 12 667 bit/s UHF 速率；
 * 公开的 Link 22 媒体编码帧观测（112.5 ms = 270 符号，3 组 59 数据 + 31 微探针）
 * 与 STANAG 4539 Annex D 一致；《宇航计测技术》2024 年“数据链信号生成方法研究”
 * 给出 UHF 3 MHz 跳频间隔与两段共 385 MHz 的频谱形态，本实现把跳频网格压缩到 ±0.25 fs
 * 表示。跳频图案、微探针码型、独特码与 PN 序列均为合成值，不与任何真实装备互通。</p>
 */
@Component
public class Link22 extends LinkProfile {

    public static final String CODE = "link22";
    public static final String NAME = "Link 22";
    public static final String EXPERIMENT_NAME = "link22-nile-media-frame";

    /** 剖面：HF 串行单音（默认）、HF Link 11 兼容、UHF。 */
    public static final String PROFILE_HF = "hf_ff";
    public static final String PROFILE_L11 = "hf_l11";
    public static final String PROFILE_UHF = "uhf_ff";
    public static final String DEFAULT_PROFILE = PROFILE_HF;

    /** HF 串行单音：112.5 ms 媒体编码帧 = 3 ×（59 数据符号 + 31 微探针符号）。 */
    public static final int HF_SYMBOL_RATE = 2_400;
    public static final int HF_FRAME_SYMBOLS = 270;
    public static final int HF_SECTIONS = 3;
    public static final int HF_DATA_SYMBOLS = 59;
    public static final int HF_PROBE_SYMBOLS = 31;
    public static final int HF_PROBE_PATTERNS = 8;
    public static final double HF_SUBCARRIER_HZ = 1_800.0;
    public static final double HF_RRC_ALPHA = 0.35;
    public static final int RRC_SPAN = 6;

    /** HF 速率档：公开表列 HF FF 为 1422–9600 bit/s，这里取 4 个标准档的调制方式。 */
    public static final String RATE_3200 = "3200";
    public static final String RATE_4800 = "4800";
    public static final String RATE_6400 = "6400";
    public static final String RATE_9600 = "9600";
    public static final String DEFAULT_RATE = RATE_4800;
    private static final Map<String, Integer> HF_BITS_PER_SYMBOL = Map.of(
            RATE_3200, 2, RATE_4800, 3, RATE_6400, 4, RATE_9600, 6);

    /** HF 档采样率：一符号 2400 Bd，三档分别是 5 / 10 / 20 个采样点；默认 24 kHz。 */
    public static final List<Integer> HF_SAMPLE_RATES = List.of(12_000, 24_000, 48_000);
    public static final int HF_DEFAULT_SAMPLE_RATE = 24_000;

    /** HF Link 11 兼容档：13.333 ms 一帧，30 bit/帧（24 数据 + 6 EDAC）。 */
    public static final double L11_FRAME_MS = 1_000.0 / 75.0;
    public static final int L11_PREAMBLE_FRAMES = 5;
    public static final int L11_REFERENCE_FRAMES = 1;
    public static final int L11_DATA_FRAMES = 12;
    public static final int L11_STOP_FRAMES = 2;
    public static final int L11_BITS_PER_FRAME = Link11.BITS_PER_FRAME;
    public static final int L11_DATA_BITS_PER_FRAME = Link11.DATA_BITS_PER_FRAME;
    public static final int L11_FRAMES =
            L11_PREAMBLE_FRAMES + L11_REFERENCE_FRAMES + L11_DATA_FRAMES + L11_STOP_FRAMES;

    /** UHF：48 ms 帧、3200 Bd、16QAM，152 符号（47.5 ms）+ 0.5 ms 帧尾保护。 */
    public static final double UHF_FRAME_MS = 48.0;
    public static final int UHF_SYMBOL_RATE = 3_200;
    public static final int UHF_FRAME_SYMBOLS = 152;
    public static final int UHF_BITS_PER_SYMBOL = 4;
    public static final int UHF_HEADER_SYMBOLS = 8;
    public static final int UHF_DATA_SYMBOLS = 144;
    public static final int UHF_HOP_SYNC_SYMBOLS = 36;
    public static final int UHF_HOP_DATA_SYMBOLS = 116;
    public static final double UHF_GUARD_MS =
            UHF_FRAME_MS - 1000.0 * UHF_FRAME_SYMBOLS / UHF_SYMBOL_RATE;
    /** 定频：8×4 + 144×4 = 608 bit/帧 = 12 667 bit/s；跳频：116×4 = 464 bit 数据（另有 36 符号同步）。 */
    public static final int UHF_FF_BITS =
            (UHF_HEADER_SYMBOLS + UHF_DATA_SYMBOLS) * UHF_BITS_PER_SYMBOL;
    public static final int UHF_HOP_BITS = UHF_HOP_DATA_SYMBOLS * UHF_BITS_PER_SYMBOL;

    /** 跳频：公开给的是 3 MHz 间隔与两段共 385 MHz 的频谱，基带压缩到 ±0.25 fs。 */
    public static final String HOP_FIXED = "fixed";
    public static final String HOP_ON = "hop";
    public static final String DEFAULT_HOPPING = HOP_FIXED;
    public static final int UHF_HOPS = 6;
    public static final double UHF_HOP_STEP = 0.10;

    public static final List<Integer> UHF_SAMPLE_RATES = List.of(48_000, 96_000, 192_000);

    /** 每块载荷：两条码字 × 两条消息 = 4 条 72 bit 消息。 */
    public static final int PAYLOAD_BITS = Link22Message.CODE_INFO_BITS * 2;

    /** 合成独特码（真实码字未公开）。 */
    private static final int UHF_UNIQUE_WORD = 0xE14B;
    private static final int UHF_SYNC_WORD = 0xE14B_7A25;

    private static final long DOMAIN_PAYLOAD = 0x2201L;
    private static final long DOMAIN_KEY = 0x2202L;
    private static final long DOMAIN_HOP = 0x2203L;

    /** HF Link 11 兼容档的固定音初相种子（该档每块波形相同，只有载荷随块变化）。 */
    private static final long L11_PHASE_SEED = 0x22_11L;

    /** 127 位 PN 扰码：真实 TSEC/扰码序列未公开，这里用固定合成序列。 */
    private static final int[] SCRAMBLER = scrambler();
    /** 8 组微探针码型，每组 31 个符号；真实序列为固定已知序列。 */
    private static final int[][] PROBES = probes();

    @Override
    public String code() {
        return CODE;
    }

    @Override
    public int order() {
        return 30;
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
                + "HF 串行档一帧 112.5 ms（3 × 59 数据符号 + 3 × 31 微探针符号），"
                + "HF Link 11 档一帧 13.333 ms 且按 16 音并行发送，"
                + "UHF 档一帧 48 ms（152 个 16QAM 符号 + 0.5 ms 帧尾保护）。"
                + "跳频把公开的 3 MHz 间隔压缩到 ±0.25 fs，是基带表示，不是真实射频频率。";
    }

    @Override
    public List<PayloadField> payloadFields(Map<String, Object> options) {
        return List.of(PayloadField.v("消息数据", PAYLOAD_BITS));
    }

    @Override
    public ConfigResponse config(StorageInfo storage) {
        List<FieldSpec> fields = List.of(
                FieldSpec.select("profile", "剖面", "HF 串行单音为默认；另外两档对应 Link 11 兼容短波与 UHF",
                        DEFAULT_PROFILE, List.of(
                                FieldSpec.FieldOption.of(PROFILE_HF, "HF 串行单音（波形 7–18）",
                                        "112.5 ms 帧 / 2400 Bd / 3 ×（59 + 31）符号", HF_SAMPLE_RATES),
                                FieldSpec.FieldOption.of(PROFILE_L11, "HF Link 11 兼容（波形 1–6）",
                                        "13.333 ms 帧 / 16 音并行 DQPSK / 2250 bit/s", HF_SAMPLE_RATES),
                                FieldSpec.FieldOption.of(PROFILE_UHF, "UHF 定频或跳频（EPM）",
                                        "48 ms 帧 / 3200 Bd / 16QAM / 12 667 bit/s", UHF_SAMPLE_RATES))),
                FieldSpec.select("rate", "HF 速率档", "改变每符号比特数，帧结构与微探针不变",
                        DEFAULT_RATE, List.of(
                                FieldSpec.FieldOption.of(RATE_3200, "3200（QPSK）",
                                        "59×2 bit/段，等效 3147 bit/s"),
                                FieldSpec.FieldOption.of(RATE_4800, "4800（8PSK）",
                                        "59×3 bit/段，等效 4720 bit/s"),
                                FieldSpec.FieldOption.of(RATE_6400, "6400（16QAM）",
                                        "59×4 bit/段，等效 6293 bit/s"),
                                FieldSpec.FieldOption.of(RATE_9600, "9600（64QAM）",
                                        "59×6 bit/段，等效 9440 bit/s")))
                        .when("profile", PROFILE_HF),
                FieldSpec.select("hopping", "UHF 传输方式", "定频为 FF；跳频为公开资料里的 EPM 模式，需要 TOD",
                        DEFAULT_HOPPING, List.of(
                                FieldSpec.FieldOption.of(HOP_FIXED, "定频（FF，默认）",
                                        "每帧 608 bit，占满 48 ms"),
                                FieldSpec.FieldOption.of(HOP_ON, "跳频（EPM）",
                                        "每帧让出 36 个符号做跳频同步，464 bit")))
                        .when("profile", PROFILE_UHF));
        return config(storage,
                ConfigFactory.sampleRateNumber(HF_DEFAULT_SAMPLE_RATE, 12_000, 192_000, 12_000,
                        "可手工输入；默认 24 kHz；HF 档限 " + ConfigFactory.rateText(HF_SAMPLE_RATES)
                                + "，UHF 档限 " + ConfigFactory.rateText(UHF_SAMPLE_RATES)),
                ConfigFactory.durationSeconds(0.96, UHF_FRAME_MS / 1000.0,
                        "一块 = 一个帧（HF 112.5 ms / Link 11 档 266.67 ms / UHF 48 ms）；按整块取整，最少 2 块"),
                fields,
                payloadFields(Map.of()));
    }

    @Override
    protected PlanResponse planValid(PlanRequest request) {
        Layout layout = layout(request.sampleRate(), request.options());
        int blocks = blockCount(request.durationMs(), layout.blockMs());

        int fs = layout.sampleRate();
        int samplesPerSymbol = layout.samplesPerSymbol();
        List<Segment> segments;
        if (layout.link11()) {
            int frame = layout.l11FrameSamples();
            segments = List.of(
                    Segment.of("前导", frame * L11_PREAMBLE_FRAMES, fs),
                    Segment.of("相位参考", frame * L11_REFERENCE_FRAMES, fs),
                    Segment.of("数据", frame * layout.l11DataFrames(), fs),
                    Segment.of("停止", frame * L11_STOP_FRAMES, fs));
        } else if (layout.hfSerial()) {
            int data = HF_DATA_SYMBOLS * samplesPerSymbol;
            int probe = HF_PROBE_SYMBOLS * samplesPerSymbol;
            segments = List.of(
                    Segment.of("数据 1", data, fs), Segment.of("微探针 1", probe, fs),
                    Segment.of("数据 2", data, fs), Segment.of("微探针 2", probe, fs),
                    Segment.of("数据 3", data, fs), Segment.of("微探针 3", probe, fs));
        } else {
            int header = (layout.hopping() ? UHF_HOP_SYNC_SYMBOLS : UHF_HEADER_SYMBOLS) * samplesPerSymbol;
            segments = List.of(
                    Segment.of(layout.hopping() ? "跳频同步" : "前导", header, fs),
                    Segment.of("数据", layout.uhfDataSymbols() * samplesPerSymbol, fs),
                    Segment.of("保护间隔", layout.blockSamples() - UHF_FRAME_SYMBOLS * samplesPerSymbol, fs));
        }
        return PlanResponse.of(CODE, fs, request.durationMs(), layout.blockSamples(), blocks,
                PlanResponse.withPeriod(segments, fs, layout.blockSamples()), payloadFields(request.options()));
    }

    @Override
    public Renderer renderer(PlanResponse plan, Map<String, Object> options, long fileSeed,
                             int[] labels, String payloadV, String payloadR) {
        Layout layout = layout(plan.sampleRate(), options);
        int blockTotal = labels.length;
        int[] hopIndex = new int[blockTotal];
        String[] streams = blockPayloads(labels, fileSeed, DOMAIN_PAYLOAD, PAYLOAD_BITS, payloadV);

        for (int block = 0; block < blockTotal; block++) {
            hopIndex[block] = hopIndex(fileSeed, block, block == 0 ? -1 : hopIndex[block - 1]);
            if (streams[block] != null && !layout.link11()) {
                streams[block] = codedStream(streams[block],
                        SeedDeriver.derive(fileSeed, DOMAIN_KEY, block), layout);
            }
        }

        return (real, imaginary, offset, blockIndex, amplitude) -> {
            String bits = streams[blockIndex];
            if (bits == null) {
                return;
            }
            if (layout.hfSerial()) {
                renderHfSerial(real, imaginary, offset, layout, bits, amplitude);
            } else if (layout.link11()) {
                renderLink11(real, imaginary, offset, layout, bits, amplitude);
            } else {
                renderUhf(real, imaginary, offset, layout, bits, hopIndex[blockIndex],
                        blockIndex, amplitude);
            }
        };
    }

    /** 码字流：⌈dataBits/288⌉ 个码字首尾相接，再截到帧容量。 */
    private static String codedStream(String payload, long keySeed, Layout layout) {
        int codewords = (layout.dataBits() + Link22Message.CODE_BITS - 1) / Link22Message.CODE_BITS;
        StringBuilder bits = new StringBuilder(codewords * Link22Message.CODE_BITS);
        for (int index = 0; index < codewords; index++) {
            int group = (index % 2) * Link22Message.CODE_INFO_BITS;
            bits.append(Link22Message.codewordBits(
                    payload.substring(group, group + Link22Message.CODE_INFO_BITS),
                    keySeed + 0x9E3779B97F4A7C15L * index));
        }
        return bits.substring(0, layout.dataBits());
    }

    /** 每块一个跳频点，相邻块不同频（真实跳频图案由 STANAG 4430 TOD 与 TRANSEC 决定）。 */
    private static int hopIndex(long fileSeed, int block, int previous) {
        long value = SeedDeriver.derive(fileSeed, DOMAIN_HOP, block);
        int index = (int) Math.floorMod(value, UHF_HOPS);
        if (index == previous) {
            index = (index + 1 + (int) Math.floorMod(value >>> 32, UHF_HOPS - 1)) % UHF_HOPS;
        }
        return index;
    }

    /** HF 串行单音：交织 → 数据符号 → 微探针 → RRC 成形 → 1800 Hz 副载波。 */
    private static void renderHfSerial(double[] real, double[] imaginary, int offset, Layout layout,
                                       String bits, double amplitude) {
        int bitsPerSymbol = layout.bitsPerSymbol();
        int perSection = layout.dataBits() / HF_SECTIONS;
        char[] interleaved = new char[layout.dataBits()];
        for (int column = 0; column < perSection; column++) {
            for (int row = 0; row < HF_SECTIONS; row++) {
                interleaved[row * perSection + column] = bits.charAt(column * HF_SECTIONS + row);
            }
        }

        double[] symRe = new double[HF_FRAME_SYMBOLS];
        double[] symIm = new double[HF_FRAME_SYMBOLS];
        int cursor = 0;
        for (int section = 0; section < HF_SECTIONS; section++) {
            int base = section * perSection;
            for (int symbol = 0; symbol < HF_DATA_SYMBOLS; symbol++) {
                int value = 0;
                for (int bit = 0; bit < bitsPerSymbol; bit++) {
                    value = (value << 1) | (scramble(interleaved[base + symbol * bitsPerSymbol + bit],
                            cursor * bitsPerSymbol + bit) - '0');
                }
                place(symRe, symIm, cursor++, bitsPerSymbol, value);
            }
            int[] probe = PROBES[section % HF_PROBE_PATTERNS];
            int mask = (1 << bitsPerSymbol) - 1;
            for (int symbol = 0; symbol < HF_PROBE_SYMBOLS; symbol++) {
                place(symRe, symIm, cursor++, bitsPerSymbol, probe[symbol] & mask);
            }
        }

        double[] filter = rrc(layout.samplesPerSymbol(), RRC_SPAN, HF_RRC_ALPHA);
        synthesize(real, imaginary, offset, layout.samplesPerSymbol(), symRe, symIm, filter,
                TWO_PI * HF_SUBCARRIER_HZ / layout.sampleRate(), 0.0);
        Signals.scaleToRms(real, imaginary, offset, layout.blockSamples(), amplitude);
    }

    /** UHF：独特码 + 帧头 + 数据，16QAM 成形，按块跳频。 */
    private static void renderUhf(double[] real, double[] imaginary, int offset, Layout layout,
                                  String bits, int hop, int blockIndex, double amplitude) {
        int headerSymbols = layout.hopping() ? UHF_HOP_SYNC_SYMBOLS : UHF_HEADER_SYMBOLS;
        double[] symRe = new double[UHF_FRAME_SYMBOLS];
        double[] symIm = new double[UHF_FRAME_SYMBOLS];
        int frameHeader = (0x3 << 12) | (blockIndex & 0x0FFF);

        if (layout.hopping()) {
            // 32 个符号的跳频同步字（4 次重复的 32 bit 独特码）+ 4 个符号的帧头
            for (int symbol = 0; symbol < headerSymbols - 4; symbol++) {
                place(symRe, symIm, symbol, UHF_BITS_PER_SYMBOL,
                        (UHF_SYNC_WORD >>> (28 - 4 * (symbol % 8))) & 0xF);
            }
            for (int tail = headerSymbols - 4; tail < headerSymbols; tail++) {
                place(symRe, symIm, tail, UHF_BITS_PER_SYMBOL,
                        (frameHeader >>> (12 - 4 * (tail - (headerSymbols - 4)))) & 0xF);
            }
        } else {
            // 4 个符号的 16 bit 独特码 + 4 个符号的 16 bit 帧头
            for (int symbol = 0; symbol < 4; symbol++) {
                place(symRe, symIm, symbol, UHF_BITS_PER_SYMBOL,
                        (UHF_UNIQUE_WORD >>> (12 - 4 * symbol)) & 0xF);
            }
            for (int symbol = 4; symbol < UHF_HEADER_SYMBOLS; symbol++) {
                place(symRe, symIm, symbol, UHF_BITS_PER_SYMBOL,
                        (frameHeader >>> (12 - 4 * (symbol - 4))) & 0xF);
            }
        }

        for (int symbol = 0; symbol < layout.uhfDataSymbols(); symbol++) {
            int value = 0;
            for (int bit = 0; bit < UHF_BITS_PER_SYMBOL; bit++) {
                value = (value << 1)
                        | (scramble(bits.charAt(symbol * UHF_BITS_PER_SYMBOL + bit),
                        headerSymbols * UHF_BITS_PER_SYMBOL + symbol * UHF_BITS_PER_SYMBOL + bit) - '0');
            }
            place(symRe, symIm, headerSymbols + symbol, UHF_BITS_PER_SYMBOL, value);
        }

        double[] filter = rrc(layout.samplesPerSymbol(), RRC_SPAN, HF_RRC_ALPHA);
        double hopHz = (hop - (UHF_HOPS - 1) / 2.0) * UHF_HOP_STEP * layout.sampleRate();
        double hopStep = layout.hopping() ? TWO_PI * hopHz / layout.sampleRate() : 0.0;
        synthesize(real, imaginary, offset, layout.samplesPerSymbol(), symRe, symIm, filter,
                0.0, hopStep);
        Signals.scaleToRms(real, imaginary, offset, UHF_FRAME_SYMBOLS * layout.samplesPerSymbol(),
                amplitude);
    }

    /**
     * HF Link 11 兼容档：直接复用 {@link Link11} 的 16 音调制器，只替换帧序列
     * （5 前导 + 1 相位参考 + 12 数据 + 2 停止；不带地址码，也没有块间隔）。
     */
    private static void renderLink11(double[] real, double[] imaginary, int offset, Layout layout,
                                     String bits, double amplitude) {
        List<Link11.Frame> frames = new ArrayList<>(L11_FRAMES);
        frames.addAll(Link11.preambleFrames(L11_PREAMBLE_FRAMES));
        frames.add(Link11.Frame.reference());
        for (int frame = 0; frame < layout.l11DataFrames(); frame++) {
            frames.add(Link11.Frame.data(Hamming30.encode(bits.substring(
                    frame * L11_DATA_BITS_PER_FRAME, (frame + 1) * L11_DATA_BITS_PER_FRAME))));
        }
        frames.addAll(Link11.stopFrames());
        Link11.renderFrames(real, imaginary, offset, layout.sampleRate(), layout.l11FrameSamples(),
                frames, amplitude, L11_PHASE_SEED);
    }

    /** RRC 成形 + 副载波/跳频搬移；输出 n 与符号 k 对齐时无额外时延。 */
    private static void synthesize(double[] real, double[] imaginary, int offset, int samplesPerSymbol,
                                   double[] symRe, double[] symIm, double[] filter,
                                   double subcarrierStep, double hopStep) {
        int taps = filter.length;
        int centre = (taps - 1) / 2;
        int total = symRe.length * samplesPerSymbol;
        double step = subcarrierStep + hopStep;
        double phase = 0.0;
        for (int n = 0; n < total; n++) {
            int position = n + centre;
            int lowest = -Math.floorDiv(-(position - taps + 1), samplesPerSymbol);
            int kMin = Math.max(0, lowest);
            int kMax = Math.min(symRe.length - 1, position / samplesPerSymbol);
            double re = 0.0;
            double im = 0.0;
            for (int k = kMin; k <= kMax; k++) {
                double h = filter[position - k * samplesPerSymbol];
                re += h * symRe[k];
                im += h * symIm[k];
            }
            if (step == 0.0) {
                real[offset + n] = re;
                imaginary[offset + n] = im;
            } else {
                double cos = Math.cos(phase);
                double sin = Math.sin(phase);
                real[offset + n] = re * cos - im * sin;
                imaginary[offset + n] = re * sin + im * cos;
                phase += step;
                if (phase > TWO_PI) {
                    phase -= TWO_PI;
                } else if (phase < -TWO_PI) {
                    phase += TWO_PI;
                }
            }
        }
    }

    /** 根升余弦滤波器，能量归一化，保证成形前后符号功率一致。 */
    private static double[] rrc(int samplesPerSymbol, int span, double alpha) {
        int taps = span * samplesPerSymbol + 1;
        int centre = (taps - 1) / 2;
        double[] filter = new double[taps];
        double energy = 0.0;
        for (int i = 0; i < taps; i++) {
            double t = (i - centre) / (double) samplesPerSymbol;
            double value;
            if (Math.abs(t) < 1e-9) {
                value = 1.0 - alpha + 4.0 * alpha / Math.PI;
            } else if (Math.abs(Math.abs(4.0 * alpha * t) - 1.0) < 1e-6) {
                value = alpha / Math.sqrt(2.0)
                        * ((1.0 + 2.0 / Math.PI) * Math.sin(Math.PI / (4.0 * alpha))
                        + (1.0 - 2.0 / Math.PI) * Math.cos(Math.PI / (4.0 * alpha)));
            } else {
                value = (Math.sin(Math.PI * t * (1.0 - alpha))
                        + 4.0 * alpha * t * Math.cos(Math.PI * t * (1.0 + alpha)))
                        / (Math.PI * t * (1.0 - Math.pow(4.0 * alpha * t, 2.0)));
            }
            filter[i] = value;
            energy += value * value;
        }
        double scale = 1.0 / Math.sqrt(energy);
        for (int i = 0; i < taps; i++) {
            filter[i] *= scale;
        }
        return filter;
    }

    private static char scramble(char bit, int index) {
        return ((bit - '0') ^ SCRAMBLER[Math.floorMod(index, SCRAMBLER.length)]) == 0 ? '0' : '1';
    }

    /** 固定 127 位 PN 序列（x^7 + x^6 + 1 的 LFSR，初态 1000001）。 */
    private static int[] scrambler() {
        int[] sequence = new int[127];
        int state = 0x41;
        for (int i = 0; i < sequence.length; i++) {
            sequence[i] = state & 1;
            int feedback = ((state >>> 6) ^ (state >>> 5)) & 1;
            state = ((state << 1) | feedback) & 0x7F;
        }
        return sequence;
    }

    /** 8 组 31 符号微探针，取值 0…63（按当前星座取模使用）。 */
    private static int[][] probes() {
        int[][] patterns = new int[HF_PROBE_PATTERNS][HF_PROBE_SYMBOLS];
        int state = 0x5A5A_1234;
        for (int pattern = 0; pattern < HF_PROBE_PATTERNS; pattern++) {
            for (int symbol = 0; symbol < HF_PROBE_SYMBOLS; symbol++) {
                state = state * 1_103_515_245 + 12_345;
                patterns[pattern][symbol] = (state >>> 19) & 0x3F;
            }
        }
        return patterns;
    }

    private static final double Q = 1.0 / Math.sqrt(2.0);

    /** 把符号值映射成星座点写到指定下标；所有星座写入都走这里，避免重复取 point[0]/point[1]。 */
    private static void place(double[] real, double[] imaginary, int index, int bitsPerSymbol, int value) {
        double[] point = constellationPoint(bitsPerSymbol, value);
        real[index] = point[0];
        imaginary[index] = point[1];
    }

    /** 各阶星座点，平均功率归一化为 1。 */
    private static double[] constellationPoint(int bitsPerSymbol, int value) {
        return switch (bitsPerSymbol) {
            case 2 -> {
                int inPhase = (value >> 1) & 0x1;
                int quadrature = value & 0x1;
                yield new double[]{inPhase == 0 ? Q : -Q, quadrature == 0 ? Q : -Q};
            }
            case 3 -> {
                double phase = TWO_PI * value / 8.0;
                yield new double[]{Math.cos(phase), Math.sin(phase)};
            }
            case 4 -> {
                int inPhase = (value >> 2) & 0x3;
                int quadrature = value & 0x3;
                yield new double[]{(2 * inPhase - 3) / Math.sqrt(10.0),
                        (2 * quadrature - 3) / Math.sqrt(10.0)};
            }
            default -> {
                int inPhase = (value >> 3) & 0x7;
                int quadrature = value & 0x7;
                yield new double[]{(2 * inPhase - 7) / Math.sqrt(42.0),
                        (2 * quadrature - 7) / Math.sqrt(42.0)};
            }
        };
    }

    /** 采样率与选项固定后的布局。 */
    public record Layout(int sampleRate, String profile, int blockSamples,
                         int samplesPerSymbol, int bitsPerSymbol, int dataBits,
                         int l11FrameSamples, int l11DataFrames,
                         int uhfDataSymbols, boolean hopping) {

        public boolean hfSerial() {
            return PROFILE_HF.equals(profile);
        }

        public boolean link11() {
            return PROFILE_L11.equals(profile);
        }

        public double blockMs() {
            return PlanResponse.ms(blockSamples, sampleRate);
        }
    }

    /** 解析并校验选项；非法值抛 IllegalArgumentException，消息可直接展示。 */
    public static Layout layout(int sampleRate, Map<String, Object> options) {
        String profile = Options.text(options, "profile", DEFAULT_PROFILE);
        return switch (profile) {
            case PROFILE_HF -> hfLayout(sampleRate, options);
            case PROFILE_L11 -> link11Layout(sampleRate);
            case PROFILE_UHF -> uhfLayout(sampleRate, options);
            default -> throw new IllegalArgumentException(
                    "剖面只能是 hf_ff（HF 串行）、hf_l11（Link 11 兼容）或 uhf_ff（UHF），当前 " + profile);
        };
    }

    private static Layout hfLayout(int sampleRate, Map<String, Object> options) {
        if (!HF_SAMPLE_RATES.contains(sampleRate)) {
            throw new IllegalArgumentException("HF 剖面采样率只支持 "
                    + ConfigFactory.rateText(HF_SAMPLE_RATES) + "（当前 " + sampleRate + " Hz）");
        }
        String rate = Options.text(options, "rate", DEFAULT_RATE);
        Integer bits = HF_BITS_PER_SYMBOL.get(rate);
        if (bits == null) {
            throw new IllegalArgumentException("HF 速率档只能是 3200 / 4800 / 6400 / 9600（当前 " + rate + "）");
        }
        int samplesPerSymbol = sampleRate / HF_SYMBOL_RATE;
        int dataBits = HF_SECTIONS * HF_DATA_SYMBOLS * bits;
        return new Layout(sampleRate, PROFILE_HF, HF_FRAME_SYMBOLS * samplesPerSymbol,
                samplesPerSymbol, bits, dataBits, 0, 0, 0, false);
    }

    private static Layout link11Layout(int sampleRate) {
        if (!HF_SAMPLE_RATES.contains(sampleRate)) {
            throw new IllegalArgumentException("HF 剖面采样率只支持 "
                    + ConfigFactory.rateText(HF_SAMPLE_RATES) + "（当前 " + sampleRate + " Hz）");
        }
        int frameSamples = (int) Math.round(L11_FRAME_MS * sampleRate / 1000.0);
        int blockSamples = L11_FRAMES * frameSamples;
        return new Layout(sampleRate, PROFILE_L11, blockSamples, 0, 0, 0,
                frameSamples, L11_DATA_FRAMES, 0, false);
    }

    private static Layout uhfLayout(int sampleRate, Map<String, Object> options) {
        if (!UHF_SAMPLE_RATES.contains(sampleRate)) {
            throw new IllegalArgumentException("UHF 剖面采样率只支持 "
                    + ConfigFactory.rateText(UHF_SAMPLE_RATES) + "（当前 " + sampleRate + " Hz）");
        }
        String hopping = Options.text(options, "hopping", DEFAULT_HOPPING);
        boolean hop;
        if (HOP_ON.equals(hopping)) {
            hop = true;
        } else if (HOP_FIXED.equals(hopping)) {
            hop = false;
        } else {
            throw new IllegalArgumentException("UHF 传输方式只能是定频（fixed）或跳频（hop），当前 " + hopping);
        }
        int samplesPerSymbol = sampleRate / UHF_SYMBOL_RATE;
        int guard = (int) Math.round(UHF_GUARD_MS * sampleRate / 1000.0);
        int blockSamples = UHF_FRAME_SYMBOLS * samplesPerSymbol + guard;
        int dataSymbols = hop ? UHF_HOP_DATA_SYMBOLS : UHF_DATA_SYMBOLS;
        return new Layout(sampleRate, PROFILE_UHF, blockSamples, samplesPerSymbol,
                UHF_BITS_PER_SYMBOL, dataSymbols * UHF_BITS_PER_SYMBOL, 0, 0, dataSymbols, hop);
    }
}

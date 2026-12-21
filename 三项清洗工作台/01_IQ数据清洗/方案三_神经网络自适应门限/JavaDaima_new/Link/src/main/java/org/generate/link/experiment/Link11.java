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
import java.util.Random;

import static org.generate.link.experiment.Signals.TWO_PI;

/**
 * Link 11 合成 16 音并行 DQPSK 实验。
 *
 * <p>按公开教材（NAVEDTRA 14088《Electronics Technician, Volume 3》第 4 章）与公开论文
 * 的通用描述建模：一块 = 一段报文，包含 5 帧前导（605 Hz + 2915 Hz 双音，2915 Hz 每帧
 * 翻转 180°）、1 帧相位参考、2 帧起始码、N 帧数据、2 帧停止码，以及可选跟在停止码后的
 * 2 帧地址码（NCS 报告+呼叫）。
 * 15 个数据音（935–2365 Hz 与 2915 Hz）同时发送，每帧以一次差分相位跳变承载 2 bit
 * （-45°/−135°/−225°/−315° 对应 11/01/00/10）；605 Hz 多普勒音不调相。</p>
 *
 * <p>频点、帧率与功率比取自公开资料；起始/停止/地址码字、加密与组网语义仍为合成值，
 * 不与任何真实装备互通。</p>
 */
@Component
public class Link11 extends LinkProfile {

    public static final String CODE = "link11";
    public static final String NAME = "Link 11";
    public static final String EXPERIMENT_NAME = "link11-synthetic-16tone-dqpsk";

    /** 每帧 24 个数据比特 + 6 个 EDAC 比特。 */
    public static final int DATA_BITS_PER_FRAME = 24;
    public static final int EDAC_BITS_PER_FRAME = 6;
    public static final int BITS_PER_FRAME = DATA_BITS_PER_FRAME + EDAC_BITS_PER_FRAME; // 30

    /** 16 音：0 号 605 Hz 多普勒音，1–14 号 935–2365 Hz，15 号 2915 Hz。 */
    public static final int DATA_TONES = 15;
    public static final int TONE_COUNT = DATA_TONES + 1;
    public static final double DOPPLER_TONE_HZ = 605.0;
    public static final double LOWEST_DATA_TONE_HZ = 935.0;
    public static final double TONE_SPACING_HZ = 110.0;
    public static final double SYNC_TONE_HZ = 2_915.0;

    /** 帧结构（帧数）。 */
    public static final int PREAMBLE_FRAMES = 5;
    public static final int PHASE_REF_FRAMES = 1;
    public static final int START_FRAMES = 2;
    public static final int STOP_FRAMES = 2;
    public static final int MAX_ADDRESS_FRAMES = 2;

    /** 数据率：2250 bps（13.333 ms/帧）或 1364 bps（22 ms/帧）。 */
    public static final String RATE_FAST = "fast";
    public static final String RATE_SLOW = "slow";
    public static final double FAST_FRAME_MS = 1_000.0 / 75.0;
    public static final double SLOW_FRAME_MS = 22.0;

    /** 采样率范围：音频基带 605–2915 Hz，12 kHz 已足够，48 kHz 为上限。 */
    public static final int MIN_SAMPLE_RATE = 12_000;
    public static final int MAX_SAMPLE_RATE = 48_000;
    public static final int DEFAULT_SAMPLE_RATE = 12_000;

    public static final double DEFAULT_GAP_MS = 2.0;
    public static final double MAX_GAP_MS = 20.0;

    /** 相对 0 dB 数据音的幅度倍数：605 Hz 常态 +6 dB，前导期间 +12 dB，同步音 +6 dB。 */
    private static final double DOPPLER_LEVEL = 2.0;
    private static final double PREAMBLE_DOPPLER_LEVEL = 4.0;
    private static final double PREAMBLE_SYNC_LEVEL = 2.0;
    private static final double DATA_LEVEL = 1.0;

    /** 16 音频率表，索引 0 为 605 Hz，索引 15 为 2915 Hz。 */
    private static final double[] TONE_HZ = toneTable();

    /** 起始码、停止码、地址码各占 2 帧；真实码字未公开，这里用固定合成码字占位。 */
    private static final String[] START_CODE = {code(0x0A5C3E1L), code(0x15A3C2DL)};
    private static final String[] STOP_CODE = {code(0x1E2D3C4L), code(0x0F1E2D3L)};
    private static final String[] ADDRESS_CODE = {code(0x2C4A6E8L), code(0x163A5C7L)};

    private static final long DOMAIN_MESSAGE = 0x6101L;
    private static final long DOMAIN_PHASES = 0x6102L;

    /** 帧角色：前导只发 605/2915 双音，相位参考帧给出 16 音初相，数据帧按 15 对 bit 跳相。 */
    public enum Kind {
        PREAMBLE, REFERENCE, DATA
    }

    /** 一帧：角色 + 该帧的 30 bit（前导与相位参考帧没有比特）。 */
    public record Frame(Kind kind, String bits) {

        public static Frame preamble() {
            return new Frame(Kind.PREAMBLE, null);
        }

        public static Frame reference() {
            return new Frame(Kind.REFERENCE, null);
        }

        public static Frame data(String bits) {
            return new Frame(Kind.DATA, bits);
        }
    }

    @Override
    public String code() {
        return CODE;
    }

    @Override
    public int order() {
        return 20;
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
                + "16 音并行 DQPSK：605 Hz 多普勒音 + 15 个数据音同时发送，每帧 30 bit "
                + "在帧边界一次性跳相；前导 5 帧为 605/2915 双音，2915 Hz 每帧翻转 180°。"
                + "合成模型不含射频、加密与组网语义。";
    }

    @Override
    public List<PayloadField> payloadFields(Map<String, Object> options) {
        int frames = Options.integer(options, "messageFrames", 2);
        if (frames != 2 && frames != 3) {
            frames = 2;
        }
        return List.of(PayloadField.v("报文数据", frames * DATA_BITS_PER_FRAME));
    }

    @Override
    public ConfigResponse config(StorageInfo storage) {
        return config(storage,
                ConfigFactory.sampleRateNumber(DEFAULT_SAMPLE_RATE, MIN_SAMPLE_RATE, MAX_SAMPLE_RATE, 1_000,
                        "12–48 kHz，可手工输入；需高于 2×2915 Hz"),
                ConfigFactory.durationSeconds(2.0, 0.1,
                        "一块 = 一段报文（前导 + 相位参考 + 起始 + 数据 + 停止 + 地址 + 间隔）；"
                                + "按整块取整，最少 2 块"),
                List.of(
                        FieldSpec.select("frameRate", "数据率", "2250 bps（13.333 ms/帧）或 1364 bps（22 ms/帧）",
                                RATE_FAST, List.of(
                                        FieldSpec.FieldOption.of(RATE_FAST, "2250 bps（快）", "30 bit / 13.333 ms"),
                                        FieldSpec.FieldOption.of(RATE_SLOW, "1364 bps（慢）", "30 bit / 22 ms"))),
                        FieldSpec.select("messageFrames", "报文长度", "每帧 24 bit 数据（另有 6 bit EDAC）",
                                "2", List.of(
                                        FieldSpec.FieldOption.of("2", "48 bit（2 帧）"),
                                        FieldSpec.FieldOption.of("3", "72 bit（3 帧）"))),
                        FieldSpec.select("addressFrames", "地址码", "应答报文无地址；NCS 报告在停止码后附 2 帧地址",
                                "2", List.of(
                                        FieldSpec.FieldOption.of("0", "无地址（应答/短广播）"),
                                        FieldSpec.FieldOption.of("2", "2 帧地址（NCS 报告+呼叫）"))),
                        FieldSpec.number("gapMs", "块间隔", "ms",
                                "0–" + (int) MAX_GAP_MS + " ms，报文之后只有噪声",
                                DEFAULT_GAP_MS, 0, MAX_GAP_MS, 0.5)),
                payloadFields(Map.of()));
    }

    @Override
    protected PlanResponse planValid(PlanRequest request) {
        Layout layout = layout(request.sampleRate(), request.options());
        int blocks = blockCount(request.durationMs(), layout.blockMs());

        int fs = layout.sampleRate();
        List<Segment> segments = PlanResponse.withPeriod(List.of(
                frameSegment("前导", PREAMBLE_FRAMES, layout),
                frameSegment("相位参考", PHASE_REF_FRAMES, layout),
                frameSegment("起始", START_FRAMES, layout),
                frameSegment("数据", layout.messageFrames(), layout),
                frameSegment("停止", layout.stopFrames(), layout),
                frameSegment("地址", layout.addressFrames(), layout),
                Segment.of("块间隔", layout.gapSamples(), fs)), fs, layout.blockSamples());
        return PlanResponse.of(CODE, fs, request.durationMs(), layout.blockSamples(),
                blocks, segments, payloadFields(request.options()));
    }

    @Override
    public Renderer renderer(PlanResponse plan, Map<String, Object> options, long fileSeed,
                             int[] labels, String payloadV, String payloadR) {
        Layout layout = layout(plan.sampleRate(), options);
        int messageBits = layout.messageFrames() * DATA_BITS_PER_FRAME;
        String[] messages = blockPayloads(labels, fileSeed, DOMAIN_MESSAGE, messageBits, payloadV);

        return (real, imaginary, offset, blockIndex, amplitude) -> {
            if (messages[blockIndex] == null) {
                return;
            }
            renderFrames(real, imaginary, offset, layout.sampleRate(), layout.frameSamples(),
                    buildFrames(layout, messages[blockIndex]), amplitude,
                    SeedDeriver.derive(fileSeed, DOMAIN_PHASES, blockIndex));
        };
    }

    /** 按帧序拼出整段报文：前导、相位参考、起始、数据、停止、地址（NCS 报告+呼叫）。 */
    private static List<Frame> buildFrames(Layout layout, String message) {
        List<Frame> frames = new ArrayList<>(PREAMBLE_FRAMES + PHASE_REF_FRAMES + START_FRAMES
                + layout.messageFrames() + STOP_FRAMES + layout.addressFrames());
        frames.addAll(preambleFrames(PREAMBLE_FRAMES));
        frames.add(Frame.reference());
        for (int frame = 0; frame < START_FRAMES; frame++) {
            frames.add(Frame.data(START_CODE[frame]));
        }
        for (int frame = 0; frame < layout.messageFrames(); frame++) {
            frames.add(Frame.data(Hamming30.encode(message.substring(
                    frame * DATA_BITS_PER_FRAME, (frame + 1) * DATA_BITS_PER_FRAME))));
        }
        frames.addAll(stopFrames());
        frames.addAll(addressFrames(layout.addressFrames()));
        return frames;
    }

    /** 前导帧重复 count 次。 */
    public static List<Frame> preambleFrames(int count) {
        List<Frame> frames = new ArrayList<>(count);
        for (int frame = 0; frame < count; frame++) {
            frames.add(Frame.preamble());
        }
        return frames;
    }

    /** 停止码（固定合成码字，2 帧）。 */
    public static List<Frame> stopFrames() {
        List<Frame> frames = new ArrayList<>(STOP_CODE.length);
        for (String code : STOP_CODE) {
            frames.add(Frame.data(code));
        }
        return frames;
    }

    /** 地址码最多 2 帧，count = 0 时不发地址。 */
    public static List<Frame> addressFrames(int count) {
        List<Frame> frames = new ArrayList<>(count);
        for (int frame = 0; frame < count && frame < ADDRESS_CODE.length; frame++) {
            frames.add(Frame.data(ADDRESS_CODE[frame]));
        }
        return frames;
    }

    /**
     * 把帧序列调制成 16 音并行 DQPSK 复基带，并把整段报文的能量定标到 amplitude。
     *
     * <p>前导只发 605/2915 两音并在帧边界翻转同步音；相位参考帧给出 16 音初相；
     * 其后每帧按 15 组数据比特一次性跳相。Link 22 的 HF Link 11 兼容档直接复用
     * 这套调制器，只替换帧序列。</p>
     */
    public static void renderFrames(double[] real, double[] imaginary, int offset, int sampleRate,
                                    int frameSamples, List<Frame> frames, double amplitude, long phaseSeed) {
        Random random = new Random(phaseSeed);
        double[] phase = new double[TONE_COUNT];
        double[] step = new double[TONE_COUNT];
        for (int tone = 0; tone < TONE_COUNT; tone++) {
            phase[tone] = random.nextDouble() * TWO_PI;
            step[tone] = TWO_PI * toneHz(tone) / sampleRate;
        }
        double[] composite = compositeLevels();
        double[] preamble = preambleLevels();

        int cursor = offset;
        for (Frame frame : frames) {
            switch (frame.kind()) {
                case PREAMBLE -> {
                    renderTones(real, imaginary, cursor, frameSamples, phase, step, preamble);
                    phase[TONE_COUNT - 1] = Signals.wrap(phase[TONE_COUNT - 1] + Math.PI);
                }
                case REFERENCE -> {
                    for (int tone = 1; tone < TONE_COUNT; tone++) {
                        phase[tone] = random.nextDouble() * TWO_PI;
                    }
                    renderTones(real, imaginary, cursor, frameSamples, phase, step, composite);
                }
                case DATA -> {
                    for (int tone = 0; tone < DATA_TONES; tone++) {
                        int first = frame.bits().charAt(2 * tone) - '0';
                        int second = frame.bits().charAt(2 * tone + 1) - '0';
                        phase[tone + 1] = Signals.wrap(phase[tone + 1] + phaseStep(first, second));
                    }
                    renderTones(real, imaginary, cursor, frameSamples, phase, step, composite);
                }
            }
            cursor += frameSamples;
        }
        Signals.scaleToRms(real, imaginary, offset, frameSamples * frames.size(), amplitude);
    }

    /** 写入一段连续音：各音按当前相位持续到下一帧边界，相位在段内连续推进。 */
    private static void renderTones(double[] real, double[] imaginary, int from, int samples,
                                    double[] phase, double[] step, double[] levels) {
        for (int i = from; i < from + samples; i++) {
            double re = 0.0;
            double im = 0.0;
            for (int tone = 0; tone < TONE_COUNT; tone++) {
                double level = levels[tone];
                if (level == 0.0) {
                    continue;
                }
                re += level * Math.cos(phase[tone]);
                im += level * Math.sin(phase[tone]);
            }
            real[i] = re;
            imaginary[i] = im;
            for (int tone = 0; tone < TONE_COUNT; tone++) {
                phase[tone] = Signals.wrap(phase[tone] + step[tone]);
            }
        }
    }

    /**
     * 差分相位增量：30 bit 从低位到高位每 2 bit 对应一个数据音，
     * 11→−45°、01→−135°、00→−225°、10→−315°（教材表 4-2 与图 4-14）。
     */
    public static double phaseStep(int first, int second) {
        int quadrant = switch ((first << 1) | second) {
            case 0b11 -> 0;
            case 0b01 -> 1;
            case 0b00 -> 2;
            default -> 3;
        };
        return Math.toRadians(-(45.0 + 90.0 * quadrant));
    }

    public static double toneHz(int index) {
        return TONE_HZ[index];
    }

    private static double[] toneTable() {
        double[] tones = new double[TONE_COUNT];
        tones[0] = DOPPLER_TONE_HZ;
        for (int tone = 1; tone < DATA_TONES; tone++) {
            tones[tone] = LOWEST_DATA_TONE_HZ + TONE_SPACING_HZ * (tone - 1);
        }
        tones[TONE_COUNT - 1] = SYNC_TONE_HZ;
        return tones;
    }

    private static double[] compositeLevels() {
        double[] levels = new double[TONE_COUNT];
        levels[0] = DOPPLER_LEVEL;
        for (int tone = 1; tone < TONE_COUNT; tone++) {
            levels[tone] = DATA_LEVEL;
        }
        return levels;
    }

    private static double[] preambleLevels() {
        double[] levels = new double[TONE_COUNT];
        levels[0] = PREAMBLE_DOPPLER_LEVEL;
        levels[TONE_COUNT - 1] = PREAMBLE_SYNC_LEVEL;
        return levels;
    }

    private static Segment frameSegment(String label, int frames, Layout layout) {
        return Segment.of(label, frames * layout.frameSamples(), layout.sampleRate());
    }

    private static String code(long value) {
        String bits = Long.toBinaryString(value);
        return "0".repeat(BITS_PER_FRAME - bits.length()) + bits;
    }

    /** 采样率与选项固定后的采样点布局。 */
    public record Layout(int sampleRate, double frameMs, int frameSamples, int gapSamples,
                         int addressFrames, int messageFrames, int stopFrames, int blockSamples) {

        public double blockMs() {
            return PlanResponse.ms(blockSamples, sampleRate);
        }
    }

    /** 解析并校验选项；非法值抛 IllegalArgumentException，消息可直接展示。 */
    public static Layout layout(int sampleRate, Map<String, Object> options) {
        if (sampleRate < MIN_SAMPLE_RATE || sampleRate > MAX_SAMPLE_RATE) {
            throw new IllegalArgumentException("采样率需在 " + MIN_SAMPLE_RATE + "–" + MAX_SAMPLE_RATE
                    + " Hz 之间（当前 " + sampleRate + " Hz）");
        }
        String rate = Options.text(options, "frameRate", RATE_FAST);
        double frameMs;
        if (RATE_FAST.equals(rate)) {
            frameMs = FAST_FRAME_MS;
        } else if (RATE_SLOW.equals(rate)) {
            frameMs = SLOW_FRAME_MS;
        } else {
            throw new IllegalArgumentException("数据率只能是 2250 bps 或 1364 bps（当前 " + rate + "）");
        }
        int messageFrames = Options.integer(options, "messageFrames", 2);
        if (messageFrames != 2 && messageFrames != 3) {
            throw new IllegalArgumentException("报文长度只能是 2 帧或 3 帧（当前 " + messageFrames + "）");
        }
        int addressFrames = Options.integer(options, "addressFrames", 2);
        if (addressFrames != 0 && addressFrames != MAX_ADDRESS_FRAMES) {
            throw new IllegalArgumentException("地址码只能是 0 帧或 " + MAX_ADDRESS_FRAMES + " 帧（当前 "
                    + addressFrames + "）");
        }
        int stopFrames = STOP_FRAMES;
        double gapMs = Options.number(options, "gapMs", DEFAULT_GAP_MS);
        if (!Double.isFinite(gapMs) || gapMs < 0 || gapMs > MAX_GAP_MS) {
            throw new IllegalArgumentException("块间隔需在 0–" + (int) MAX_GAP_MS + " ms 之间（当前 " + gapMs + "）");
        }

        int frameSamples = (int) Math.round(sampleRate * frameMs / 1000.0);
        int gapSamples = (int) Math.round(gapMs * sampleRate / 1000.0);
        int frames = PREAMBLE_FRAMES + PHASE_REF_FRAMES + START_FRAMES + addressFrames + messageFrames + stopFrames;
        int blockSamples = frames * frameSamples + gapSamples;
        return new Layout(sampleRate, frameMs, frameSamples, gapSamples,
                addressFrames, messageFrames, stopFrames, blockSamples);
    }
}

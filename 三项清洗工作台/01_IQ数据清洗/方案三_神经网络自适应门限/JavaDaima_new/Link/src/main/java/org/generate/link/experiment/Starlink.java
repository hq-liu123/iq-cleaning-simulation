package org.generate.link.experiment;

import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.FieldSpec;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.PlanResponse.Segment;
import org.generate.link.repo.StorageInfo;
import org.generate.link.service.SeedDeriver;
import org.springframework.stereotype.Component;

import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Starlink Ku 下行单信道 OFDM 复基带仿真：公开的帧时序与帧头序列 + 合成业务符号。
 *
 * <p>时间结构：采样率固定 240 MS/s，1024 点 FFT、32 点循环前缀，一个时隙 1056 点（4.4 µs）；
 * 一帧 = 302 个时隙 + 1088 点保护间隔 = 320000 点、周期 1/750 s（约 1.3333 ms）。时隙 0 是 PSS
 * （时域直接生成），时隙 1 是 SSS（1020 个非零频域系数，原始 IFFT 下标 2–1021），时隙 2–5 是控制头，
 * 6–299 是业务区，300 是 CM1SS，301 是 CSS。</p>
 *
 * <p>频率结构：240 MHz 复基带单信道，子载波间隔 234375 Hz（= 240 MHz / 1024）。普通 OFDM 符号
 * 两端各留 2 个空载波，因此只有 1020 个子载波承载数据。</p>
 *
 * <p>复用系统的块口径：一块 = 一帧。{@code labels=1} 的块渲染一帧；{@code labels=0} 的块保留整帧
 * 时长、只有噪声（相当于该帧空闲），所以帧网格始终按 320000 点对齐。受公共块分配约束，信号帧之间
 * 至少隔一个空闲帧。整帧有效区（318912 点）定标到 E|s|² = 10^(SNR/10)，保护间隔填 0。</p>
 *
 * <p>PSS 的 128 位序列与 SSS 的 1020 个 2 bit 相位取自公开论文给出的十六进制常数，与 Python
 * 参考实现逐点一致；控制头、业务区、CM1SS 与 CSS 是合成符号（随机 4QAM / 16QAM 占位），
 * 不能用于检验真实业务译码。随机占位用 {@link java.util.Random}，与参考实现的 PCG64 不逐点相同。</p>
 *
 * <p>参考：Starlink Ku 下行单信道复基带 IQ 仿真说明（arXiv 2210.11578v3，表 II、图 5–6、
 * 式（35）–（40））。本模型只复现帧时序与帧头同步波形，不对应任何真实载荷、编码或射频参数。</p>
 */
@Component
public class Starlink extends LinkProfile {

    public static final String CODE = "starlink";
    public static final String NAME = "Starlink";
    public static final String EXPERIMENT_NAME = "starlink-ku-ofdm-synthetic";

    /** 240 MS/s、1024 点 FFT、32 点循环前缀：时隙 1056 点、子载波间隔 234375 Hz。 */
    public static final int SAMPLE_RATE = 240_000_000;
    public static final int FFT_SIZE = 1024;
    public static final int CYCLIC_PREFIX = 32;
    public static final int SLOT_SAMPLES = CYCLIC_PREFIX + FFT_SIZE;

    /** 普通 OFDM 符号只占原始 IFFT 下标 2–1021，两端共 4 个下标是中央空载波。 */
    public static final int FIRST_ACTIVE_BIN = 2;
    public static final int ACTIVE_BINS = 1020;

    /** 一帧 = 302 个时隙 + 1088 点保护间隔 = 320000 点，周期 1/750 s。 */
    public static final int SLOTS_PER_FRAME = 302;
    public static final int GUARD_SAMPLES = 1088;
    public static final int ACTIVE_SAMPLES = SLOTS_PER_FRAME * SLOT_SAMPLES;
    public static final int FRAME_SAMPLES = ACTIVE_SAMPLES + GUARD_SAMPLES;

    /** 时隙分配：0 = PSS、1 = SSS、2–5 = 控制头、6–299 = 业务区、300 = CM1SS、301 = CSS。 */
    public static final int PSS_SLOT = 0;
    public static final int SSS_SLOT = 1;
    public static final int FIRST_CONTROL_SLOT = 2;
    public static final int CONTROL_SLOTS = 4;
    public static final int FIRST_DATA_SLOT = 6;
    public static final int DATA_SLOTS = 294;
    public static final int CM1SS_SLOT = 300;
    public static final int CSS_SLOT = 301;

    /** 论文在部分帧的第 6–12 时隙观测到 16QAM，共 7 个时隙；其余业务时隙仍是 4QAM。 */
    public static final int SIXTEEN_QAM_SLOTS = 7;

    /** PSS：128 位差分相位序列（最低位优先）。 */
    public static final String PSS_HEX = "C1B5D191024D3DC3F8EC52FAA16F3958";

    /** SSS：1020 个 2 bit 相位索引（最低位优先取两位，每两位一个四相系数）。 */
    public static final String SSS_HEX = """
            BD 565D 5064 E9B3 A949 58F2 8624 DED5
            6094 6199 F5B4 0F0E 4FB5 EFCB 473B 4C24
            B2D1 E0BD 01A6 A04D 5017 DE91 A8EC C0DA
            09EB FE57 F9F1 B44C 532F 161C 583A 4249
            0A5C 09F2 A117 F9A2 8F9B 2FD5 47A7 4C44
            BABB 4BE8 5DA6 A62B 1235 E2AD 084C 0018
            0142 A8F7 F357 DEC4 F313 16BC 58FA 4049
            09A3 FCA7 F88E 4219 02B6 A258 0AE8 0308
            03F6 5809 DB34 7F59 0DBC 46F0 10EB E3A2
            5C06 0D74 429F C46B DF9B 6371 9279 798D
            232C 5ABA 2741 22FF 66AD 7E44 9F44 CB40
            C49C 24A1 E262 9F5B FE82 CE53 1FDC 34F8
            C64A 43A9 63F4 0D5B 71BD E6FB 2F13 492D
            6F2E 8544 B21D 4497 22C6 3518 0342 CD00
            26A1 E7F7 E80E 91B1 75E8 52F9 1976 7E5A
            F9B6 E909 AF36 2F52 18E2 B908 DC00 5803
            """;

    /** CSS 固定种子：频域系数各帧复用，不随块索引变化。 */
    private static final long CSS_SEED = 301L;

    /** 逐帧随机符号的种子域；与噪声、载荷、载波初相域互不相关。 */
    private static final long DOMAIN_SYMBOLS = 0x5A17L;

    /** 数据星座：基线 4QAM，或业务区前 7 个时隙改用 16QAM。 */
    public static final String CONSTELLATION_4QAM = "4qam";
    public static final String CONSTELLATION_16QAM = "16qam";
    public static final String DEFAULT_CONSTELLATION = CONSTELLATION_4QAM;

    /** 16QAM 电平 ±1/±3 缩放到单位平均功率，整帧的 E|s|² 因此仍是 1。 */
    private static final double QAM16_SCALE = 1.0 / Math.sqrt(10.0);

    /** 三个固定符号（PSS、SSS、CSS）与采样率无关，类加载时算一次。 */
    private static final double[][] PSS = pssSymbol();
    private static final double[][] SSS = ofdmSymbol(sssBins());
    private static final double[][] CSS = ofdmSymbol(qpskBins(new Random(CSS_SEED)));

    @Override
    public String code() {
        return CODE;
    }

    @Override
    public int order() {
        return 50;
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
                + "复采样率固定 240 MS/s（1024 点 FFT、234375 Hz 子载波间隔）：一帧 320000 点 = "
                + "302 个 1056 点时隙（32 点前缀 + 1024 点有效段）+ 1088 点保护间隔，帧周期 1.3333 ms。"
                + "PSS/SSS 用公开序列，控制头、业务区、CM1SS 与 CSS 是合成符号，不能用于检验真实业务译码。"
                + "一块 = 一帧：labels=0 的块保留整帧时长、只有噪声（相当于该帧空闲），"
                + "帧网格始终按 320000 点对齐。";
    }

    @Override
    public ConfigResponse config(StorageInfo storage) {
        return config(storage,
                ConfigFactory.sampleRateNumber(SAMPLE_RATE, SAMPLE_RATE, SAMPLE_RATE, 1_000_000,
                        "固定 240 MHz：1024 点 FFT / 234375 Hz 子载波间隔 / 1056 点时隙，"
                                + "帧结构按整数采样点定义，改采样率就不成立"),
                ConfigFactory.durationSeconds(4.0 / 750.0, 1.0 / 750.0,
                        "一块 = 一帧（302 个时隙 + 1088 点保护间隔 = 320000 点 / 1.3333 ms）；"
                                + "按整帧取整，最少 2 帧（默认 4 帧）"),
                List.of(
                        FieldSpec.select("constellation", "数据星座",
                                "论文在部分帧的第 6–12 时隙观测到 16QAM；其余业务时隙保持 4QAM",
                                DEFAULT_CONSTELLATION, List.of(
                                        FieldSpec.FieldOption.of(CONSTELLATION_4QAM, "4QAM（基线）",
                                                "全部业务时隙都用 4QAM"),
                                        FieldSpec.FieldOption.of(CONSTELLATION_16QAM, "16QAM（第 6–12 时隙）",
                                                "业务区前 7 个时隙改用 16QAM，其余仍为 4QAM"))),
                        FieldSpec.number("cfoHz", "载波频偏", "Hz",
                                "常数频偏（不是多普勒模型）；0 表示理想参考帧，正值上偏",
                                0.0, -1_000_000.0, 1_000_000.0, 1_000)),
                payloadFields(Map.of()));
    }

    @Override
    protected PlanResponse planValid(PlanRequest request) {
        Layout layout = layout(request.sampleRate());
        double cfoHz = cfoHz(request.options());
        if (!Double.isFinite(cfoHz) || Math.abs(cfoHz) >= layout.sampleRate() / 2.0) {
            throw new IllegalArgumentException(
                    "载波频偏需在 ±" + layout.sampleRate() / 2 / 1_000_000 + " MHz 以内（当前 " + cfoHz + " Hz）");
        }
        sixteenQam(request.options());
        int blocks = blockCount(request.durationMs(), layout.blockMs());

        int fs = layout.sampleRate();
        List<Segment> segments = PlanResponse.withPeriod(List.of(
                Segment.of("PSS", layout.slotSamples(), fs),
                Segment.of("SSS", layout.slotSamples(), fs),
                Segment.of("控制头（推测）", CONTROL_SLOTS * layout.slotSamples(), fs),
                Segment.of("业务区", DATA_SLOTS * layout.slotSamples(), fs),
                Segment.of("CM1SS", layout.slotSamples(), fs),
                Segment.of("CSS", layout.slotSamples(), fs),
                Segment.of("保护间隔", layout.guardSamples(), fs)), fs, layout.frameSamples());
        return PlanResponse.of(CODE, fs, request.durationMs(), layout.frameSamples(), blocks, segments,
                payloadFields(request.options()));
    }

    @Override
    public Renderer renderer(PlanResponse plan, Map<String, Object> options, long fileSeed,
                             int[] labels, String payloadV, String payloadR) {
        Layout layout = layout(plan.sampleRate());
        boolean sixteenQam = sixteenQam(options);
        double cfoHz = cfoHz(options);

        return (real, imaginary, offset, blockIndex, amplitude) -> {
            if (labels[blockIndex] != 1) {
                return;
            }
            if (offset < 0 || offset + layout.frameSamples() > real.length) {
                throw new IllegalStateException("帧 " + blockIndex + " 超出缓冲区");
            }
            Random random = new Random(SeedDeriver.derive(fileSeed, DOMAIN_SYMBOLS, blockIndex));
            renderFrame(real, imaginary, offset, amplitude, random, sixteenQam);
            applyCfo(real, imaginary, offset, cfoHz, layout.sampleRate());
        };
    }

    /** 一帧：三个固定符号 + 控制头 4 个时隙 + 业务区 294 个时隙 + CM1SS，保护间隔留零。 */
    private static void renderFrame(double[] real, double[] imaginary, int offset, double amplitude,
                                    Random random, boolean sixteenQam) {
        copy(PSS, real, imaginary, offset + PSS_SLOT * SLOT_SAMPLES);
        copy(SSS, real, imaginary, offset + SSS_SLOT * SLOT_SAMPLES);

        double[] binRe = new double[ACTIVE_BINS];
        double[] binIm = new double[ACTIVE_BINS];
        double[] specRe = new double[FFT_SIZE];
        double[] specIm = new double[FFT_SIZE];

        for (int i = 0; i < CONTROL_SLOTS; i++) {
            qpsk(random, binRe, binIm);
            renderSlot(real, imaginary, offset + (FIRST_CONTROL_SLOT + i) * SLOT_SAMPLES,
                    binRe, binIm, specRe, specIm);
        }
        for (int i = 0; i < DATA_SLOTS; i++) {
            if (sixteenQam && i < SIXTEEN_QAM_SLOTS) {
                qam16(random, binRe, binIm);
            } else {
                qpsk(random, binRe, binIm);
            }
            renderSlot(real, imaginary, offset + (FIRST_DATA_SLOT + i) * SLOT_SAMPLES,
                    binRe, binIm, specRe, specIm);
        }
        qpsk(random, binRe, binIm);
        renderSlot(real, imaginary, offset + CM1SS_SLOT * SLOT_SAMPLES, binRe, binIm, specRe, specIm);
        copy(CSS, real, imaginary, offset + CSS_SLOT * SLOT_SAMPLES);

        // 整帧有效区定标到 E|s|² = amplitude²；保护间隔保持为 0（与其它链路的功率口径一致）。
        Signals.scaleToRms(real, imaginary, offset, ACTIVE_SAMPLES, amplitude);
    }

    private static void copy(double[][] symbol, double[] real, double[] imaginary, int start) {
        System.arraycopy(symbol[0], 0, real, start, SLOT_SAMPLES);
        System.arraycopy(symbol[1], 0, imaginary, start, SLOT_SAMPLES);
    }

    /** 1020 个频域系数 → 一个 1056 点时隙：1024 点 IFFT 后接 32 点循环前缀。 */
    private static void renderSlot(double[] real, double[] imaginary, int start,
                                   double[] binRe, double[] binIm,
                                   double[] specRe, double[] specIm) {
        Arrays.fill(specRe, 0.0);
        Arrays.fill(specIm, 0.0);
        System.arraycopy(binRe, 0, specRe, FIRST_ACTIVE_BIN, ACTIVE_BINS);
        System.arraycopy(binIm, 0, specIm, FIRST_ACTIVE_BIN, ACTIVE_BINS);
        transform(specRe, specIm, true);

        // 参考实现：useful = ifft(spectrum) × 1024 / √1020，因此时域均方为 1。
        double scale = FFT_SIZE / Math.sqrt(ACTIVE_BINS);
        for (int i = 0; i < FFT_SIZE; i++) {
            real[start + CYCLIC_PREFIX + i] = specRe[i] * scale;
            imaginary[start + CYCLIC_PREFIX + i] = specIm[i] * scale;
        }
        for (int i = 0; i < CYCLIC_PREFIX; i++) {
            real[start + i] = real[start + FFT_SIZE + i];
            imaginary[start + i] = imaginary[start + FFT_SIZE + i];
        }
    }

    /** PSS：128 位按最低位优先做 ±1 差分相位累加，前缀取反号，随后整段重复 7 次。 */
    private static double[][] pssSymbol() {
        BigInteger bits = new BigInteger(PSS_HEX, 16);
        double[] phase = new double[128];
        double cumulative = 0.0;
        for (int i = 0; i < phase.length; i++) {
            cumulative += 2.0 * (bits.testBit(i) ? 1 : 0) - 1.0;
            phase[i] = Math.PI * (-0.25 - cumulative / 2.0);
        }

        double[] real = new double[SLOT_SAMPLES];
        double[] imaginary = new double[SLOT_SAMPLES];
        for (int i = 0; i < CYCLIC_PREFIX; i++) {
            real[i] = -Math.cos(phase[128 - CYCLIC_PREFIX + i]);
            imaginary[i] = -Math.sin(phase[128 - CYCLIC_PREFIX + i]);
        }
        for (int copy = 0; copy < 8; copy++) {
            double sign = copy == 0 ? -1.0 : 1.0;   // 第一段 -u，随后 7 段 u
            for (int i = 0; i < 128; i++) {
                int index = CYCLIC_PREFIX + copy * 128 + i;
                real[index] = sign * Math.cos(phase[i]);
                imaginary[index] = sign * Math.sin(phase[i]);
            }
        }
        return new double[][]{real, imaginary};
    }

    /** SSS：每两位一个四相系数 1/j/−1/−j，按下标 2–1021 填入频域。 */
    private static double[][] sssBins() {
        BigInteger code = new BigInteger(SSS_HEX.replaceAll("\\s+", ""), 16);
        double[] real = new double[ACTIVE_BINS];
        double[] imaginary = new double[ACTIVE_BINS];
        for (int i = 0; i < ACTIVE_BINS; i++) {
            int phase = code.shiftRight(2 * i).and(BigInteger.valueOf(3)).intValue();
            switch (phase) {
                case 0 -> real[i] = 1.0;
                case 1 -> imaginary[i] = 1.0;
                case 2 -> real[i] = -1.0;
                default -> imaginary[i] = -1.0;
            }
        }
        return new double[][]{real, imaginary};
    }

    private static double[][] ofdmSymbol(double[][] bins) {
        double[] real = new double[SLOT_SAMPLES];
        double[] imaginary = new double[SLOT_SAMPLES];
        renderSlot(real, imaginary, 0, bins[0], bins[1], new double[FFT_SIZE], new double[FFT_SIZE]);
        return new double[][]{real, imaginary};
    }

    private static double[][] qpskBins(Random random) {
        double[] real = new double[ACTIVE_BINS];
        double[] imaginary = new double[ACTIVE_BINS];
        qpsk(random, real, imaginary);
        return new double[][]{real, imaginary};
    }

    /** 单位模 4QAM：exp(j(π/4 + kπ/2))，四点在 (±1±j)/√2。 */
    private static void qpsk(Random random, double[] binRe, double[] binIm) {
        for (int i = 0; i < ACTIVE_BINS; i++) {
            double angle = Math.PI / 4.0 + Math.PI / 2.0 * random.nextInt(4);
            binRe[i] = Math.cos(angle);
            binIm[i] = Math.sin(angle);
        }
    }

    /** 16QAM：I/Q 各取 ±1/±3 后缩放到单位平均功率，整帧 E|s|² 仍为 1。 */
    private static void qam16(Random random, double[] binRe, double[] binIm) {
        for (int i = 0; i < ACTIVE_BINS; i++) {
            binRe[i] = (2 * random.nextInt(4) - 3) * QAM16_SCALE;
            binIm[i] = (2 * random.nextInt(4) - 3) * QAM16_SCALE;
        }
    }

    /** 常数频偏：以文件起点为相位参考，每 1024 点用精确相位重算，避免递推累积误差。 */
    private static void applyCfo(double[] real, double[] imaginary, int offset, double cfoHz, int sampleRate) {
        if (cfoHz == 0.0) {
            return;
        }
        double step = Signals.TWO_PI * cfoHz / sampleRate;
        double stepRe = Math.cos(step);
        double stepIm = Math.sin(step);
        for (int start = 0; start < FRAME_SAMPLES; start += 1024) {
            int length = Math.min(1024, FRAME_SAMPLES - start);
            double phase = step * (offset + start);
            double cos = Math.cos(phase);
            double sin = Math.sin(phase);
            int base = offset + start;
            for (int i = 0; i < length; i++) {
                double re = real[base + i];
                double im = imaginary[base + i];
                real[base + i] = re * cos - im * sin;
                imaginary[base + i] = re * sin + im * cos;
                double next = cos * stepRe - sin * stepIm;
                sin = cos * stepIm + sin * stepRe;
                cos = next;
            }
        }
    }

    private static boolean sixteenQam(Map<String, Object> options) {
        String name = Options.text(options, "constellation", DEFAULT_CONSTELLATION);
        return switch (name) {
            case CONSTELLATION_4QAM -> false;
            case CONSTELLATION_16QAM -> true;
            default -> throw new IllegalArgumentException(
                    "数据星座只能是 4QAM 或 16QAM（当前 " + name + "）");
        };
    }

    private static double cfoHz(Map<String, Object> options) {
        return Options.number(options, "cfoHz", 0.0);
    }

    /**
     * 就地基 2 FFT：{@code inverse=false} 为 e^(−j2πkn/N) 的正变换，
     * {@code inverse=true} 为 e^(+j2πkn/N) 的逆变换（含 1/N）。
     */
    static void transform(double[] real, double[] imaginary, boolean inverse) {
        int size = real.length;
        for (int i = 1, j = 0; i < size; i++) {
            int bit = size >> 1;
            for (; (j & bit) != 0; bit >>= 1) {
                j ^= bit;
            }
            j ^= bit;
            if (i < j) {
                double value = real[i];
                real[i] = real[j];
                real[j] = value;
                value = imaginary[i];
                imaginary[i] = imaginary[j];
                imaginary[j] = value;
            }
        }
        for (int length = 2; length <= size; length <<= 1) {
            double angle = (inverse ? 2.0 : -2.0) * Math.PI / length;
            double stepRe = Math.cos(angle);
            double stepIm = Math.sin(angle);
            int half = length >> 1;
            for (int start = 0; start < size; start += length) {
                double wRe = 1.0;
                double wIm = 0.0;
                for (int k = 0; k < half; k++) {
                    int even = start + k;
                    int odd = even + half;
                    double oddRe = real[odd] * wRe - imaginary[odd] * wIm;
                    double oddIm = real[odd] * wIm + imaginary[odd] * wRe;
                    real[odd] = real[even] - oddRe;
                    imaginary[odd] = imaginary[even] - oddIm;
                    real[even] += oddRe;
                    imaginary[even] += oddIm;
                    double nextRe = wRe * stepRe - wIm * stepIm;
                    wIm = wRe * stepIm + wIm * stepRe;
                    wRe = nextRe;
                }
            }
        }
        if (inverse) {
            for (int i = 0; i < size; i++) {
                real[i] /= size;
                imaginary[i] /= size;
            }
        }
    }

    /** 固定采样率下的帧布局；块数用它未取整的帧长反推，界面展示用 {@link #frameMs()}。 */
    public record Layout(int sampleRate, int slotSamples, int frameSamples, int guardSamples,
                         int activeSamples) {

        public double blockMs() {
            return frameSamples * 1000.0 / sampleRate;
        }

        public double frameMs() {
            return PlanResponse.ms(frameSamples, sampleRate);
        }
    }

    /** 校验采样率并给出帧布局；只支持 240 MHz，其它值抛 IllegalArgumentException。 */
    public static Layout layout(int sampleRate) {
        if (sampleRate != SAMPLE_RATE) {
            throw new IllegalArgumentException("采样率固定为 240 MHz（1024 点 FFT / 234375 Hz 子载波间隔 / "
                    + "1056 点时隙；当前 " + sampleRate + " Hz）");
        }
        return new Layout(sampleRate, SLOT_SAMPLES, FRAME_SAMPLES, GUARD_SAMPLES, ACTIVE_SAMPLES);
    }
}

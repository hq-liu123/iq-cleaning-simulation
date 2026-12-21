package org.generate.link.experiment;

/**
 * Link 22 消息级 RS(36,21) 分组码，符号域 GF(2^8)。
 *
 * <p>本原多项式 {@code x^8+x^4+x^3+x^2+1}（0x11D），生成多项式根为 α^1…α^15，
 * 因此 21 个信息符号后有 15 个校验符号，可纠 7 个符号错误。码字按“信息在前、校验在后”
 * 的系统码输出，36 个符号正好是 288 bit，对应 Link 22 一条消息的外码块。</p>
 *
 * <p>参考：Link 22 消息处理链（战术消息 → 加密 → CRC-16 → RS&lt;36,21&gt;）见
 * {@code LinkSystem-master/Link22/Readme.md}；GF(256) 与 RS 编码规则为标准代数构造，
 * 与具体装备的码表无关。</p>
 */
public final class ReedSolomon256 {

    /** 码字符号数 n。 */
    public static final int SYMBOLS = 36;
    /** 信息符号数 k。 */
    public static final int INFO = 21;
    /** 校验符号数 n−k。 */
    public static final int PARITY = SYMBOLS - INFO;
    /** 可纠符号数 t。 */
    public static final int CORRECTABLE = PARITY / 2;

    private static final int FIELD = 256;
    private static final int ORDER = FIELD - 1;
    private static final int PRIMITIVE = 0x11D;

    /** 指数表长度取 2×255，乘法时不必取模。 */
    private static final int[] EXP = new int[2 * ORDER];
    private static final int[] LOG = new int[FIELD];
    /** 生成多项式，按升幂存放，长度 16，最高项系数为 1。 */
    private static final int[] GENERATOR;

    static {
        int value = 1;
        for (int i = 0; i < ORDER; i++) {
            EXP[i] = value;
            LOG[value] = i;
            value <<= 1;
            if ((value & FIELD) != 0) {
                value ^= PRIMITIVE;
            }
        }
        for (int i = ORDER; i < EXP.length; i++) {
            EXP[i] = EXP[i - ORDER];
        }
        GENERATOR = buildGenerator();
    }

    private ReedSolomon256() {
    }

    /** g(x) = ∏(x − α^i)，i = 1…15。 */
    private static int[] buildGenerator() {
        int[] poly = new int[PARITY + 1];
        poly[0] = 1;
        int degree = 1;
        for (int root = 1; root <= PARITY; root++) {
            int[] next = new int[PARITY + 1];
            int alpha = EXP[root];
            for (int power = 0; power < degree; power++) {
                if (poly[power] == 0) {
                    continue;
                }
                next[power + 1] ^= poly[power];
                next[power] ^= multiply(poly[power], alpha);
            }
            poly = next;
            degree++;
        }
        return poly;
    }

    /** GF(2^8) 乘法。 */
    public static int multiply(int left, int right) {
        if (left == 0 || right == 0) {
            return 0;
        }
        return EXP[LOG[left] + LOG[right]];
    }

    /** 系统编码：21 个信息符号 → 36 个符号（信息 + 15 个校验）。 */
    public static byte[] encode(byte[] info) {
        if (info == null || info.length != INFO) {
            throw new IllegalArgumentException("RS(36,21) 信息符号必须是 " + INFO + " 个");
        }
        int[] work = new int[SYMBOLS];
        for (int i = 0; i < INFO; i++) {
            work[SYMBOLS - 1 - i] = info[i] & 0xFF;
        }
        for (int power = SYMBOLS - 1; power >= PARITY; power--) {
            int coefficient = work[power];
            if (coefficient == 0) {
                continue;
            }
            int log = LOG[coefficient];
            for (int j = 0; j <= PARITY; j++) {
                if (GENERATOR[j] == 0) {
                    continue;
                }
                work[power - PARITY + j] ^= EXP[log + LOG[GENERATOR[j]]];
            }
        }
        byte[] code = new byte[SYMBOLS];
        for (int i = 0; i < INFO; i++) {
            code[i] = info[i];
        }
        for (int j = 0; j < PARITY; j++) {
            code[INFO + j] = (byte) work[PARITY - 1 - j];
        }
        return code;
    }

    /** 15 个校验子 S_i = c(α^i)，全零表示无错。 */
    public static int[] syndromes(byte[] code) {
        if (code == null || code.length != SYMBOLS) {
            throw new IllegalArgumentException("RS(36,21) 码字必须是 " + SYMBOLS + " 个符号");
        }
        int[] result = new int[PARITY];
        for (int i = 0; i < PARITY; i++) {
            int root = EXP[i + 1];
            int value = 0;
            for (byte symbol : code) {
                value = multiply(value, root) ^ (symbol & 0xFF);
            }
            result[i] = value;
        }
        return result;
    }

    public static boolean isValid(byte[] code) {
        for (int syndrome : syndromes(code)) {
            if (syndrome != 0) {
                return false;
            }
        }
        return true;
    }
}

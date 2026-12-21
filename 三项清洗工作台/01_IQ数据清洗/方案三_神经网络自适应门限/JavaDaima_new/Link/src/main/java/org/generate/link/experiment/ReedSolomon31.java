package org.generate.link.experiment;

/**
 * Link 16 / JTIDS 的 GF(32) 里德-所罗门码：(31,15)，每符号 5 bit，16 个校验符号，可纠 8 个符号错。
 *
 * <p>本征多项式取 x^5 + x^2 + 1，生成多项式根为 α^1…α^16；编码为系统码，
 * 输出 31 个符号，前 15 个是信息符号。报头用的 (16,7) 码由 (31,15) 缩短 8 个信息符号
 * 得到 (23,7)，再删去末尾 7 个校验符号得到，最小距离 10，可纠 4 个符号错。</p>
 *
 * <p>真实设备的加扰、交织与译码细节未公开，这里只实现公开文献描述的编码结构，
 * 用于生成有正确码字结构的合成波形。</p>
 */
public final class ReedSolomon31 {

    /** 码长、信息符号数与可纠符号数。 */
    public static final int SYMBOLS = 31;
    public static final int INFO = 15;
    public static final int PARITY = SYMBOLS - INFO;
    public static final int CORRECTABLE = PARITY / 2;

    /** 报头 (16,7) 码：7 个信息符号，9 个校验符号，可纠 4 个符号错。 */
    public static final int HEADER_SYMBOLS = 16;
    public static final int HEADER_INFO = 7;
    /** 缩短码前面补的零信息符号数：15 − 7 = 8。 */
    public static final int HEADER_SHORTENED = INFO - HEADER_INFO;

    private static final int FIELD = 32;
    private static final int PRIMITIVE = 0b100101; // x^5 + x^2 + 1
    private static final int ORDER = FIELD - 1;    // 31

    private static final int[] EXP = new int[ORDER];
    private static final int[] LOG = new int[FIELD];
    private static final int[] GENERATOR;

    static {
        int value = 1;
        for (int power = 0; power < ORDER; power++) {
            EXP[power] = value;
            LOG[value] = power;
            value <<= 1;
            if ((value & FIELD) != 0) {
                value ^= PRIMITIVE;
            }
            value &= FIELD - 1;
        }
        GENERATOR = generator();
    }

    private ReedSolomon31() {
    }

    /** 15 个信息符号 → 31 个码字符号（前 15 个为信息符号）。 */
    public static int[] encode(int[] info) {
        if (info == null || info.length != INFO) {
            throw new IllegalArgumentException("RS(31,15) 需要 " + INFO + " 个信息符号");
        }
        int[] work = new int[SYMBOLS];
        System.arraycopy(info, 0, work, 0, INFO);
        for (int symbol = 0; symbol < INFO; symbol++) {
            int coefficient = work[symbol];
            if (coefficient == 0) {
                continue;
            }
            for (int term = 0; term < GENERATOR.length; term++) {
                work[symbol + term] ^= multiply(GENERATOR[term], coefficient);
            }
        }
        int[] codeword = new int[SYMBOLS];
        System.arraycopy(info, 0, codeword, 0, INFO);
        System.arraycopy(work, INFO, codeword, INFO, PARITY);
        return codeword;
    }

    /** 7 个报头符号 → 16 个 (16,7) 码字符号（前面是信息符号，后面 9 个校验符号）。 */
    public static int[] headerEncode(int[] info) {
        if (info == null || info.length != HEADER_INFO) {
            throw new IllegalArgumentException("报头码需要 " + HEADER_INFO + " 个信息符号");
        }
        int[] padded = new int[INFO];
        System.arraycopy(info, 0, padded, HEADER_SHORTENED, HEADER_INFO);
        int[] codeword = encode(padded);
        int[] header = new int[HEADER_SYMBOLS];
        System.arraycopy(codeword, HEADER_SHORTENED, header, 0, HEADER_SYMBOLS);
        return header;
    }

    /** 16 个校验子；全 0 表示是合法码字。 */
    public static int[] syndromes(int[] codeword) {
        if (codeword == null || codeword.length != SYMBOLS) {
            throw new IllegalArgumentException("RS(31,15) 码字需要 " + SYMBOLS + " 个符号");
        }
        int[] result = new int[PARITY];
        for (int root = 1; root <= PARITY; root++) {
            int alpha = EXP[root % ORDER];
            int value = 0;
            for (int symbol : codeword) {
                value = multiply(value, alpha) ^ symbol;
            }
            result[root - 1] = value;
        }
        return result;
    }

    /** 是否是合法码字（校验子全 0）。 */
    public static boolean isValid(int[] codeword) {
        for (int syndrome : syndromes(codeword)) {
            if (syndrome != 0) {
                return false;
            }
        }
        return true;
    }

    public static int multiply(int a, int b) {
        if (a == 0 || b == 0) {
            return 0;
        }
        return EXP[(LOG[a] + LOG[b]) % ORDER];
    }

    /** 生成多项式 g(x) = ∏(x − α^j)，j = 1…16，按高次到低次存储，共 17 项。 */
    private static int[] generator() {
        int[] polynomial = {1};
        for (int root = 1; root <= PARITY; root++) {
            int alpha = EXP[root % ORDER];
            int[] next = new int[polynomial.length + 1];
            for (int term = 0; term < polynomial.length; term++) {
                next[term] ^= polynomial[term];
                next[term + 1] ^= multiply(polynomial[term], alpha);
            }
            polynomial = next;
        }
        return polynomial;
    }
}

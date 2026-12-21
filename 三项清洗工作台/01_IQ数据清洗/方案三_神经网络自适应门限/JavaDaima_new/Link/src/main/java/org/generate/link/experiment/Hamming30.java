package org.generate.link.experiment;

/**
 * Link 11 的 (30,24) 纠错码：24 bit 数据后附 6 bit 校验（EDAC / Hamming bits）。
 *
 * <p>公开教材只说明 6 个校验位由 24 个数据位的特定组合奇偶校验产生、可以纠正 1 bit 错误，
 * 没有给出具体生成矩阵。这里采用一个满足单比特纠错的标准系统码：
 * 校验矩阵 {@code H = [A | I6]}，24 个数据位对应 6 位互不相同的非零列（且避开 6 个单位列），
 * 因此任意单比特错误的伴随式都能唯一指认错误位置。</p>
 */
public final class Hamming30 {

    public static final int DATA_BITS = 24;
    public static final int CHECK_BITS = 6;
    public static final int WORD_BITS = DATA_BITS + CHECK_BITS;

    /** 数据位对应的校验矩阵列：3..63 中剔除 2 的幂（那些留给 6 个校验位）。 */
    private static final int[] COLUMNS = columns();

    private Hamming30() {
    }

    private static int[] columns() {
        int[] result = new int[DATA_BITS];
        int next = 0;
        for (int value = 3; value < (1 << CHECK_BITS) && next < DATA_BITS; value++) {
            if (Integer.bitCount(value) == 1) {
                continue;
            }
            result[next++] = value;
        }
        return result;
    }

    /** 24 bit 数据 → 30 bit 码字（前 24 位为数据，后 6 位为校验）。 */
    public static String encode(String data) {
        requireBits(data, DATA_BITS, "数据");
        StringBuilder word = new StringBuilder(WORD_BITS).append(data);
        for (int check = 0; check < CHECK_BITS; check++) {
            int parity = 0;
            for (int bit = 0; bit < DATA_BITS; bit++) {
                if (((COLUMNS[bit] >> check) & 1) != 0 && data.charAt(bit) == '1') {
                    parity ^= 1;
                }
            }
            word.append(parity);
        }
        return word.toString();
    }

    /**
     * 30 bit 码字 → 24 bit 数据，并尝试纠正 1 bit 错误。
     *
     * @return 纠正后的数据；{@code corrected} 表示发生过纠正；
     *         {@code uncorrectable} 表示伴随式不对应任何单比特错误（例如 2 bit 错误）。
     */
    public static Decoded decode(String word) {
        requireBits(word, WORD_BITS, "码字");
        int syndrome = 0;
        for (int check = 0; check < CHECK_BITS; check++) {
            int parity = word.charAt(DATA_BITS + check) - '0';
            for (int bit = 0; bit < DATA_BITS; bit++) {
                if (((COLUMNS[bit] >> check) & 1) != 0 && word.charAt(bit) == '1') {
                    parity ^= 1;
                }
            }
            syndrome |= parity << check;
        }
        String data = word.substring(0, DATA_BITS);
        if (syndrome == 0) {
            return new Decoded(data, false, false);
        }
        int position = positionOf(syndrome);
        if (position < 0) {
            return new Decoded(data, false, true);
        }
        if (position >= DATA_BITS) {
            return new Decoded(data, true, false);
        }
        char[] bits = data.toCharArray();
        bits[position] = bits[position] == '1' ? '0' : '1';
        return new Decoded(new String(bits), true, false);
    }

    private static int positionOf(int syndrome) {
        for (int bit = 0; bit < DATA_BITS; bit++) {
            if (COLUMNS[bit] == syndrome) {
                return bit;
            }
        }
        if (Integer.bitCount(syndrome) == 1) {
            return DATA_BITS + Integer.numberOfTrailingZeros(syndrome);
        }
        return -1;
    }

    private static void requireBits(String bits, int length, String what) {
        if (bits == null || bits.length() != length || bits.chars().anyMatch(c -> c != '0' && c != '1')) {
            throw new IllegalArgumentException(what + "必须是 " + length + " 位 0/1 串");
        }
    }

    /** 解码结果：数据和/或校验位被纠正时为 {@code corrected}。 */
    public record Decoded(String data, boolean corrected, boolean uncorrectable) {
    }
}

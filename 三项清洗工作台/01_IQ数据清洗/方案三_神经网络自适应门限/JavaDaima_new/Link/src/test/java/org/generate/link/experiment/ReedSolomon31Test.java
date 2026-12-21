package org.generate.link.experiment;

import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.assertj.core.api.Assertions.assertThat;

class ReedSolomon31Test {

    @Test
    void encodesSystematicCodewordsWithZeroSyndromes() {
        Random random = new Random(20261130L);
        for (int trial = 0; trial < 64; trial++) {
            int[] info = new int[ReedSolomon31.INFO];
            for (int symbol = 0; symbol < info.length; symbol++) {
                info[symbol] = random.nextInt(32);
            }
            int[] codeword = ReedSolomon31.encode(info);
            assertThat(codeword).hasSize(31);
            assertThat(codeword).startsWith(info);
            assertThat(ReedSolomon31.isValid(codeword)).isTrue();
        }
    }

    @Test
    void detectsAnySingleSymbolError() {
        int[] info = new int[ReedSolomon31.INFO];
        for (int symbol = 0; symbol < info.length; symbol++) {
            info[symbol] = (symbol * 7 + 3) & 0b11111;
        }
        int[] codeword = ReedSolomon31.encode(info);
        for (int position = 0; position < codeword.length; position++) {
            int[] damaged = codeword.clone();
            damaged[position] ^= 0b10101;
            assertThat(ReedSolomon31.isValid(damaged)).as("第 " + position + " 个符号出错").isFalse();
        }
    }

    @Test
    void headerCodeMatchesShortenedThenPuncturedRs() {
        Random random = new Random(16L);
        for (int trial = 0; trial < 32; trial++) {
            int[] info = new int[ReedSolomon31.HEADER_INFO];
            for (int symbol = 0; symbol < info.length; symbol++) {
                info[symbol] = random.nextInt(32);
            }
            int[] header = ReedSolomon31.headerEncode(info);
            assertThat(header).hasSize(16);
            assertThat(header).startsWith(info);

            int[] padded = new int[ReedSolomon31.INFO];
            System.arraycopy(info, 0, padded, ReedSolomon31.HEADER_SHORTENED, info.length);
            int[] full = ReedSolomon31.encode(padded);
            int[] parity = new int[9];
            System.arraycopy(full, ReedSolomon31.INFO, parity, 0, parity.length);
            assertThat(header).endsWith(parity);
        }
    }
}

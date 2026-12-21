package org.generate.link.experiment;

import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.Random;

import static org.assertj.core.api.Assertions.assertThat;

class ReedSolomon256Test {

    @Test
    void codeIsSystematicAndHasZeroSyndromes() {
        assertThat(ReedSolomon256.SYMBOLS).isEqualTo(36);
        assertThat(ReedSolomon256.INFO).isEqualTo(21);
        assertThat(ReedSolomon256.PARITY).isEqualTo(15);
        assertThat(ReedSolomon256.CORRECTABLE).isEqualTo(7);

        Random random = new Random(22);
        for (int trial = 0; trial < 24; trial++) {
            byte[] info = new byte[ReedSolomon256.INFO];
            random.nextBytes(info);
            byte[] code = ReedSolomon256.encode(info);

            assertThat(code).hasSize(36);
            assertThat(Arrays.copyOf(code, ReedSolomon256.INFO)).containsExactly(info);
            assertThat(ReedSolomon256.syndromes(code)).containsOnly(0);
            assertThat(ReedSolomon256.isValid(code)).isTrue();
        }
    }

    @Test
    void everySingleSymbolErrorBreaksTheSyndromes() {
        byte[] info = new byte[ReedSolomon256.INFO];
        for (int symbol = 0; symbol < ReedSolomon256.INFO; symbol++) {
            info[symbol] = (byte) (symbol * 7 + 1);
        }
        byte[] code = ReedSolomon256.encode(info);
        for (int position = 0; position < ReedSolomon256.SYMBOLS; position++) {
            byte[] damaged = code.clone();
            damaged[position] ^= 0x5A;
            assertThat(ReedSolomon256.isValid(damaged))
                    .as("第 " + position + " 个符号出错应被检出")
                    .isFalse();
        }
    }

    @Test
    void allZeroInfoGivesAllZeroCodeword() {
        byte[] code = ReedSolomon256.encode(new byte[ReedSolomon256.INFO]);
        assertThat(code).containsOnly((byte) 0);
    }
}

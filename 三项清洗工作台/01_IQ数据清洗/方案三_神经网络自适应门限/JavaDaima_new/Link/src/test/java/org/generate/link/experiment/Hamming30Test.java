package org.generate.link.experiment;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class Hamming30Test {

    private static final String DATA = "101100111000111100001111";

    @Test
    void encodedWordKeepsDataAndAddsSixCheckBits() {
        String word = Hamming30.encode(DATA);
        assertThat(word).hasSize(30).startsWith(DATA).matches("[01]{30}");
        assertThat(Hamming30.decode(word).data()).isEqualTo(DATA);
        assertThat(Hamming30.decode(word).corrected()).isFalse();
        assertThat(Hamming30.decode(word).uncorrectable()).isFalse();
    }

    @Test
    void everySingleBitErrorIsCorrected() {
        String word = Hamming30.encode(DATA);
        for (int bit = 0; bit < Hamming30.WORD_BITS; bit++) {
            Hamming30.Decoded decoded = Hamming30.decode(flip(word, bit));
            assertThat(decoded.uncorrectable()).as("bit %s", bit).isFalse();
            assertThat(decoded.corrected()).as("bit %s", bit).isTrue();
            assertThat(decoded.data()).as("bit %s", bit).isEqualTo(DATA);
        }
    }

    @Test
    void rejectWrongLengthOrNonBinaryInput() {
        assertThatThrownBy(() -> Hamming30.encode("0101")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> Hamming30.decode("0".repeat(29))).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> Hamming30.encode("0".repeat(23) + "2"))
                .isInstanceOf(IllegalArgumentException.class);
    }

    private static String flip(String bits, int position) {
        char[] chars = bits.toCharArray();
        chars[position] = chars[position] == '1' ? '0' : '1';
        return new String(chars);
    }
}

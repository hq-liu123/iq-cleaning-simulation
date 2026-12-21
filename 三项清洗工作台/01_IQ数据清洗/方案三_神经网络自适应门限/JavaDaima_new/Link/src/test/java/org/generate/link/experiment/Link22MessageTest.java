package org.generate.link.experiment;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.assertj.core.api.Assertions.assertThat;

class Link22MessageTest {

    private static final String INFO_BITS = "10110".repeat(28) + "1011"; // 144 bit

    private static byte[] hex(String text) {
        byte[] bytes = new byte[text.length() / 2];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) Integer.parseInt(text.substring(2 * i, 2 * i + 2), 16);
        }
        return bytes;
    }

    @Test
    void aesMatchesTheFips197Vector() {
        byte[] key = hex("000102030405060708090a0b0c0d0e0f");
        byte[] plain = hex("00112233445566778899aabbccddeeff");
        assertThat(new Aes128(key).encrypt(plain))
                .containsExactly(hex("69c4e0d86a7b0430d8cdb78070b4c55a"));
    }

    @Test
    void aesKeystreamIsDeterministicAndKeyed() {
        byte[] first = Aes128.keystream(42L, 18);
        assertThat(first).hasSize(18);
        assertThat(Aes128.keystream(42L, 18)).containsExactly(first);
        assertThat(Arrays.equals(first, Aes128.keystream(43L, 18))).isFalse();
    }

    @Test
    void crc16MatchesTheCrc16CcittReference() {
        assertThat(Link22Message.crc16("123456789".getBytes(StandardCharsets.US_ASCII)))
                .isEqualTo(0x29B1);
    }

    @Test
    void codewordIs288BitsAndPassesRsCheck() {
        String bits = Link22Message.codewordBits(INFO_BITS, 7L);
        assertThat(bits).hasSize(288).matches("[01]{288}");
        assertThat(Link22Message.codewordBits(INFO_BITS, 7L)).isEqualTo(bits);
        assertThat(Link22Message.codewordBits(INFO_BITS, 8L)).isNotEqualTo(bits);

        byte[] code = Link22Message.codeword(INFO_BITS, 7L);
        assertThat(code).hasSize(36);
        assertThat(ReedSolomon256.isValid(code)).isTrue();
        assertThat(Link22Message.unpackBits(code)).isEqualTo(bits);
    }

    @Test
    void informationFieldKeepsTheDocumentedCrcAndReservedBytes() {
        byte[] code = Link22Message.codeword(INFO_BITS, 11L);
        int crc = ((code[0] & 0xFF) << 8) | (code[1] & 0xFF);
        assertThat(Link22Message.crc16(Arrays.copyOfRange(code, 2, 20))).isEqualTo(crc);
        assertThat(code[20]).isZero();
        assertThat(Link22Message.packBits(INFO_BITS)).hasSize(18);
    }
}

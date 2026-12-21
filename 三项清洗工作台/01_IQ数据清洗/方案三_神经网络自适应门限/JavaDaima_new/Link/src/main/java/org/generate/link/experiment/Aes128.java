package org.generate.link.experiment;

import java.util.Random;

/**
 * AES-128 单分组加密（FIPS-197），只用于 Link 22 消息层里“加密”这一步。
 *
 * <p>Link 22 真实的链路级加密是保密的 LLC 7M COMSEC 设备，公开资料只说明它提供
 * “完整性 + 基于时间的加密”。{@code LinkSystem-master/Link22/Readme.md} 给出的处理链
 * 是“战术消息 → AES → CRC-16 → RS&lt;36,21&gt;”，所以这里用标准 AES-128 承担那一步：
 * 18 字节消息用 CTR 模式的密钥流逐字节异或，密钥与初始计数块由种子派生，
 * 保证同一批实验可复现。S 盒、轮密钥、列混合都按 FIPS-197 计算，可用官方测试向量验证。</p>
 */
public final class Aes128 {

    private static final int ROUNDS = 10;
    private static final int[] SBOX = sbox();
    private static final int[] RCON = {
            0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36};

    /** 44 个 32 bit 轮密钥字。 */
    private final int[] roundKeys = new int[4 * (ROUNDS + 1)];

    public Aes128(byte[] key) {
        if (key == null || key.length != 16) {
            throw new IllegalArgumentException("AES-128 密钥必须是 16 字节");
        }
        expandKey(key);
    }

    /** 派生密钥流：CTR 模式，前 12 字节为随机初始向量，末 4 字节为分组计数。 */
    public static byte[] keystream(long seed, int length) {
        if (length < 0) {
            throw new IllegalArgumentException("密钥流长度不能为负");
        }
        Random random = new Random(seed);
        byte[] key = new byte[16];
        byte[] counter = new byte[16];
        random.nextBytes(key);
        random.nextBytes(counter);
        Aes128 aes = new Aes128(key);
        byte[] stream = new byte[length];
        for (int offset = 0, index = 0; offset < length; offset += 16, index++) {
            counter[12] = (byte) (index >>> 24);
            counter[13] = (byte) (index >>> 16);
            counter[14] = (byte) (index >>> 8);
            counter[15] = (byte) index;
            byte[] block = aes.encrypt(counter);
            System.arraycopy(block, 0, stream, offset, Math.min(16, length - offset));
        }
        return stream;
    }

    /** 加密一个 16 字节分组，返回新数组。 */
    public byte[] encrypt(byte[] block) {
        if (block == null || block.length != 16) {
            throw new IllegalArgumentException("AES 分组必须是 16 字节");
        }
        byte[] state = block.clone();
        addRoundKey(state, 0);
        for (int round = 1; round <= ROUNDS; round++) {
            subBytes(state);
            shiftRows(state);
            if (round != ROUNDS) {
                mixColumns(state);
            }
            addRoundKey(state, round);
        }
        return state;
    }

    private void expandKey(byte[] key) {
        for (int word = 0; word < 4; word++) {
            roundKeys[word] = ((key[4 * word] & 0xFF) << 24)
                    | ((key[4 * word + 1] & 0xFF) << 16)
                    | ((key[4 * word + 2] & 0xFF) << 8)
                    | (key[4 * word + 3] & 0xFF);
        }
        for (int word = 4; word < roundKeys.length; word++) {
            int temp = roundKeys[word - 1];
            if (word % 4 == 0) {
                temp = subWord(Integer.rotateLeft(temp, 8)) ^ (RCON[word / 4 - 1] << 24);
            }
            roundKeys[word] = roundKeys[word - 4] ^ temp;
        }
    }

    private static int subWord(int word) {
        return (SBOX[(word >>> 24) & 0xFF] << 24)
                | (SBOX[(word >>> 16) & 0xFF] << 16)
                | (SBOX[(word >>> 8) & 0xFF] << 8)
                | SBOX[word & 0xFF];
    }

    /** state[r + 4c]，与 FIPS-197 的列优先排布一致。 */
    private void addRoundKey(byte[] state, int round) {
        for (int column = 0; column < 4; column++) {
            int word = roundKeys[4 * round + column];
            for (int row = 0; row < 4; row++) {
                state[row + 4 * column] ^= (byte) ((word >>> (24 - 8 * row)) & 0xFF);
            }
        }
    }

    private static void subBytes(byte[] state) {
        for (int i = 0; i < 16; i++) {
            state[i] = (byte) SBOX[state[i] & 0xFF];
        }
    }

    private static void shiftRows(byte[] state) {
        byte[] copy = state.clone();
        for (int row = 0; row < 4; row++) {
            for (int column = 0; column < 4; column++) {
                state[row + 4 * column] = copy[row + 4 * ((column + row) % 4)];
            }
        }
    }

    private static void mixColumns(byte[] state) {
        for (int column = 0; column < 4; column++) {
            int base = 4 * column;
            int a0 = state[base] & 0xFF;
            int a1 = state[base + 1] & 0xFF;
            int a2 = state[base + 2] & 0xFF;
            int a3 = state[base + 3] & 0xFF;
            int mixed = a0 ^ a1 ^ a2 ^ a3;
            state[base] = (byte) (a0 ^ mixed ^ xtime(a0 ^ a1));
            state[base + 1] = (byte) (a1 ^ mixed ^ xtime(a1 ^ a2));
            state[base + 2] = (byte) (a2 ^ mixed ^ xtime(a2 ^ a3));
            state[base + 3] = (byte) (a3 ^ mixed ^ xtime(a3 ^ a0));
        }
    }

    private static int xtime(int value) {
        int doubled = (value << 1) & 0xFF;
        return (value & 0x80) != 0 ? doubled ^ 0x1B : doubled;
    }

    /** GF(2^8) 乘法（AES 的 0x11B 域）。 */
    private static int galoisMultiply(int left, int right) {
        int product = 0;
        int a = left;
        int b = right;
        for (int bit = 0; bit < 8; bit++) {
            if ((b & 1) != 0) {
                product ^= a;
            }
            int high = a & 0x80;
            a = (a << 1) & 0xFF;
            if (high != 0) {
                a ^= 0x1B;
            }
            b >>= 1;
        }
        return product;
    }

    /** 由“乘法逆元 + 仿射变换”算出 S 盒，不写死 256 字节表。 */
    private static int[] sbox() {
        int[] box = new int[256];
        for (int value = 0; value < 256; value++) {
            int inverse = 0;
            if (value != 0) {
                for (int candidate = 1; candidate < 256; candidate++) {
                    if (galoisMultiply(value, candidate) == 1) {
                        inverse = candidate;
                        break;
                    }
                }
            }
            int rotated = inverse;
            int sum = inverse;
            for (int bit = 0; bit < 4; bit++) {
                rotated = ((rotated << 1) | (rotated >>> 7)) & 0xFF;
                sum ^= rotated;
            }
            box[value] = sum ^ 0x63;
        }
        return box;
    }
}

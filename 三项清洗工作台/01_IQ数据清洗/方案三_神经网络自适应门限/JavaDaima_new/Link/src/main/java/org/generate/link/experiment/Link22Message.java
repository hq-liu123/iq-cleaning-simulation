package org.generate.link.experiment;

/**
 * Link 22 消息层编解码链：战术消息 → 加密 → CRC-16 → RS(36,21)。
 *
 * <p>按 {@code LinkSystem-master/Link22/Readme.md} 记录的流程建模：
 * 两条 72 bit 战术消息拼成 18 字节，用 AES-128（CTR 模式）加密后计算 CRC-16，
 * 前面加 2 字节校验、后面补 1 个保留字节凑成 21 字节，再做 RS(36,21) 得到 36 字节
 * （288 bit）的码字。一帧 288 bit 的码流直接交给信号层调制。</p>
 *
 * <p>真实 Link 22 的加密由保密的 LLC 7M 完成，CRC 与 RS 的具体码表也未公开；
 * 这里 AES、CRC-16/CCITT 与 GF(256) 上的 RS 都是标准算法，可用公开测试向量验证，
 * 但码字内容与任何真实装备不一致。</p>
 */
public final class Link22Message {

    /** 一条战术消息的载荷位数。 */
    public static final int MESSAGE_BITS = 72;
    /** 一个码字里拼两条消息。 */
    public static final int MESSAGES_PER_CODEWORD = 2;
    /** 加密前的消息字节数：72 × 2 / 8 = 18。 */
    public static final int MESSAGE_BYTES = MESSAGE_BITS * MESSAGES_PER_CODEWORD / 8;
    /** 编码前的信息字节数：2 字节 CRC + 18 字节密文 + 1 字节保留。 */
    public static final int INFO_BYTES = ReedSolomon256.INFO;
    /** 编码后的码字字节数。 */
    public static final int CODE_BYTES = ReedSolomon256.SYMBOLS;
    /** 一个码字承载的信息位数（两条消息）。 */
    public static final int CODE_INFO_BITS = MESSAGE_BITS * MESSAGES_PER_CODEWORD;
    /** 一个码字的位数。 */
    public static final int CODE_BITS = CODE_BYTES * 8;

    private static final int CRC_POLYNOMIAL = 0x1021;
    private static final int CRC_INIT = 0xFFFF;
    private static final int RESERVED_BYTE = 20;

    private Link22Message() {
    }

    /** 288 bit 码字位串。 */
    public static String codewordBits(String infoBits, long keySeed) {
        return unpackBits(codeword(infoBits, keySeed));
    }

    /** 144 bit → 36 字节码字。 */
    public static byte[] codeword(String infoBits, long keySeed) {
        if (infoBits == null || infoBits.length() != CODE_INFO_BITS) {
            throw new IllegalArgumentException("一组消息必须是 " + CODE_INFO_BITS + " bit");
        }
        byte[] plain = packBits(infoBits);
        byte[] cipher = new byte[MESSAGE_BYTES];
        byte[] key = Aes128.keystream(keySeed, MESSAGE_BYTES);
        for (int i = 0; i < MESSAGE_BYTES; i++) {
            cipher[i] = (byte) (plain[i] ^ key[i]);
        }
        int crc = crc16(cipher);
        byte[] info = new byte[INFO_BYTES];
        info[0] = (byte) (crc >>> 8);
        info[1] = (byte) crc;
        System.arraycopy(cipher, 0, info, 2, MESSAGE_BYTES);
        info[RESERVED_BYTE] = 0;
        return ReedSolomon256.encode(info);
    }

    /** CRC-16/CCITT（poly 0x1021，初值 0xFFFF，不反转）。 */
    public static int crc16(byte[] data) {
        int crc = CRC_INIT;
        for (byte value : data) {
            crc ^= (value & 0xFF) << 8;
            for (int bit = 0; bit < 8; bit++) {
                crc = (crc & 0x8000) != 0 ? ((crc << 1) ^ CRC_POLYNOMIAL) : (crc << 1);
                crc &= 0xFFFF;
            }
        }
        return crc;
    }

    /** 位串按高位在前打包成字节。 */
    public static byte[] packBits(String bits) {
        if (bits.length() % 8 != 0) {
            throw new IllegalArgumentException("位串长度必须是 8 的整数倍");
        }
        byte[] bytes = new byte[bits.length() / 8];
        for (int i = 0; i < bytes.length; i++) {
            int value = 0;
            for (int bit = 0; bit < 8; bit++) {
                value = (value << 1) | (bits.charAt(8 * i + bit) - '0');
            }
            bytes[i] = (byte) value;
        }
        return bytes;
    }

    /** 字节按高位在前展开成位串。 */
    public static String unpackBits(byte[] bytes) {
        StringBuilder bits = new StringBuilder(bytes.length * 8);
        for (byte value : bytes) {
            for (int bit = 7; bit >= 0; bit--) {
                bits.append(((value >>> bit) & 1) == 0 ? '0' : '1');
            }
        }
        return bits.toString();
    }
}

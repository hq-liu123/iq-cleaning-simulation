package org.generate.link.mat;

import org.generate.link.util.AtomicFiles;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.List;

/**
 * 最小 MAT v5（Level 5）写入器，不依赖第三方 MAT 库。
 *
 * <p>只写未压缩的标准 MAT 数组：double、uint8、char、int64 和复数 double 列向量。
 * 文件先写入同目录临时文件，调用 {@link #commit()} 后才原子替换到最终路径，
 * 因此异常或进程中断不会留下半成品最终文件。</p>
 */
public final class MatV5Writer implements AutoCloseable {

    private static final int MI_INT8 = 1;
    private static final int MI_UINT8 = 2;
    private static final int MI_UINT16 = 4;
    private static final int MI_INT32 = 5;
    private static final int MI_UINT32 = 6;
    private static final int MI_DOUBLE = 9;
    private static final int MI_INT64 = 12;
    private static final int MI_MATRIX = 14;

    private static final int MX_CHAR = 4;
    private static final int MX_DOUBLE = 6;
    private static final int MX_UINT8 = 9;
    private static final int MX_INT64 = 14;

    private static final int COMPLEX_FLAG = 0x0800;

    private final Path target;
    private final Path temp;
    private final FileChannel channel;
    private final ByteBuffer buffer = ByteBuffer.allocate(64 * 1024).order(ByteOrder.LITTLE_ENDIAN);
    private boolean committed;

    public MatV5Writer(Path target) throws IOException {
        this.target = target.toAbsolutePath().normalize();
        Path parent = this.target.getParent();
        if (parent == null) {
            throw new IOException("MAT target has no parent directory: " + target);
        }
        Files.createDirectories(parent);
        this.temp = AtomicFiles.tempFor(this.target);
        this.channel = FileChannel.open(temp,
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
        writeHeader();
    }

    private void writeHeader() throws IOException {
        byte[] header = new byte[128];
        Arrays.fill(header, 0, 116, (byte) ' ');
        byte[] text = "MATLAB 5.0 MAT-file, Platform: Java, Created by: Link synthetic 2FSK"
                .getBytes(StandardCharsets.US_ASCII);
        System.arraycopy(text, 0, header, 0, Math.min(text.length, 116));
        header[124] = 0x00;
        header[125] = 0x01; // 0x0100 little-endian
        header[126] = 'I';
        header[127] = 'M';
        channel.write(ByteBuffer.wrap(header));
    }

    public void writeDoubleScalar(String name, double value) throws IOException {
        writeMatrixHeader(name, MX_DOUBLE, 1, 1, 8, 0, false);
        putDouble(value);
    }

    public void writeUint8Vector(String name, int[] values) throws IOException {
        long bytes = values.length;
        writeMatrixHeader(name, MX_UINT8, 1, values.length, bytes, 0, false);
        for (int value : values) {
            putByte(value & 0xFF);
        }
        padElement(bytes);
    }

    public void writeInt64Vector(String name, long[] values) throws IOException {
        writeMatrixHeader(name, MX_INT64, 1, values.length, (long) values.length * 8, 0, false);
        for (long value : values) {
            putLong(value);
        }
    }

    /**
     * 写 1×N 的 char 数组。MAT v5 的 char 以 UTF-16 码元存放，而 SciPy 默认按字节解码，
     * 因此这里只接受 ASCII，非 ASCII 直接报错，避免写出读取器解析不了的字符串。
     */
    public void writeChar(String name, String value) throws IOException {
        requireAscii(name, value);
        long bytes = (long) value.length() * 2;
        writeMatrixHeader(name, MX_CHAR, 1, value.length(), bytes, 0, false);
        for (int i = 0; i < value.length(); i++) {
            putShort((short) value.charAt(i));
        }
        padElement(bytes);
    }

    /**
     * 写 rows×cols 的 char 矩阵；每行长度必须等于 cols。
     * MAT 数据按列优先存放，因此按列遍历行。
     */
    public void writeCharMatrix(String name, List<String> rows, int cols) throws IOException {
        int rowCount = rows.size();
        if (cols <= 0) {
            throw new IOException("char matrix column count must be positive");
        }
        for (String row : rows) {
            if (row.length() != cols) {
                throw new IOException("char matrix row length " + row.length() + " != " + cols);
            }
            requireAscii(name, row);
        }
        long dataBytes = (long) rowCount * cols * 2;
        writeMatrixHeader(name, MX_CHAR, rowCount, cols, dataBytes, 0, false);
        for (int col = 0; col < cols; col++) {
            for (String row : rows) {
                putShort((short) row.charAt(col));
            }
        }
        padElement(dataBytes);
    }

    /** 写 N×1 复数 double 列向量：先实部后虚部，MAT 标志位标记 complex。 */
    public void writeComplexDoubleColumn(String name, double[] real, double[] imaginary) throws IOException {
        if (real.length != imaginary.length) {
            throw new IllegalArgumentException("real/imaginary length mismatch");
        }
        long bytes = (long) real.length * 8;
        writeMatrixHeader(name, MX_DOUBLE, real.length, 1, bytes, bytes, true);
        writeDoubles(real);
        pad(bytes);
        putTag(MI_DOUBLE, bytes); // 复数矩阵的虚部是第二个独立数据元素
        writeDoubles(imaginary);
        pad(bytes);
    }

    private void writeMatrixHeader(String name, int mxClass, int rows, int cols,
                                   long data1Bytes, long data2Bytes, boolean complex) throws IOException {
        byte[] nameBytes = name.getBytes(StandardCharsets.US_ASCII);
        long payload = 16L + 16L
                + 8L + nameBytes.length + pad8(nameBytes.length)
                + elementSize(data1Bytes)
                + (complex ? elementSize(data2Bytes) : 0L);
        putTag(MI_MATRIX, payload);

        putTag(MI_UINT32, 8);
        putInt(mxClass | (complex ? COMPLEX_FLAG : 0));
        putInt(0); // nzmax

        putTag(MI_INT32, 8);
        putInt(rows);
        putInt(cols);

        putTag(MI_INT8, nameBytes.length);
        put(nameBytes);
        pad(nameBytes.length);

        int dataType = dataType(mxClass);
        putDataTag(dataType, data1Bytes);
    }

    /**
     * 数据元素标签：MAT v5 规定不超过 4 字节的数据用 4 字节头（2 字节类型 + 2 字节长度）
     * 加 4 字节内联数据表示，只有更大的数据才用 8 字节标签另起一段。
     */
    private void putDataTag(int type, long bytes) throws IOException {
        if (bytes <= 4) {
            putShort((short) type);
            putShort((short) bytes);
        } else {
            putTag(type, bytes);
        }
    }

    /** 数据元素占用字节数：小元素固定 8 字节（标签 + 内联数据），其余为标签 + 数据 + 补齐。 */
    private static long elementSize(long dataBytes) {
        return dataBytes <= 4 ? 8 : 8 + dataBytes + pad8(dataBytes);
    }

    /** 数据元素尾部：小元素补满内联的 4 字节，其余补齐到 8 字节边界。 */
    private void padElement(long bytes) throws IOException {
        if (bytes <= 4) {
            for (long i = bytes; i < 4; i++) {
                putByte(0);
            }
        } else {
            pad(bytes);
        }
    }

    private static void requireAscii(String name, String value) throws IOException {
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (ch > 0x7F) {
                throw new IOException("MAT char data must be ASCII: \"" + name
                        + "\" contains U+" + Integer.toHexString(ch).toUpperCase());
            }
        }
    }

    private void writeDoubles(double[] values) throws IOException {
        for (double value : values) {
            putDouble(value);
        }
    }

    /** 写入前保证缓冲区至少还能放下 bytes 个字节，不够就先刷盘。 */
    private void ensure(int bytes) throws IOException {
        if (buffer.remaining() < bytes) {
            flush();
        }
    }

    private void putTag(int type, long size) throws IOException {
        if (size > Integer.MAX_VALUE) {
            throw new IOException("MAT element too large: " + size);
        }
        putInt(type);
        putInt((int) size);
    }

    private void putInt(int value) throws IOException {
        ensure(4);
        buffer.putInt(value);
    }

    private void putLong(long value) throws IOException {
        ensure(8);
        buffer.putLong(value);
    }

    private void putShort(short value) throws IOException {
        ensure(2);
        buffer.putShort(value);
    }

    private void putDouble(double value) throws IOException {
        ensure(8);
        buffer.putDouble(value);
    }

    private void putByte(int value) throws IOException {
        ensure(1);
        buffer.put((byte) value);
    }

    private void put(byte[] bytes) throws IOException {
        if (bytes.length >= buffer.capacity()) {
            flush();
            ByteBuffer direct = ByteBuffer.wrap(bytes);
            while (direct.hasRemaining()) {
                channel.write(direct);
            }
            return;
        }
        if (buffer.remaining() < bytes.length) {
            flush();
        }
        buffer.put(bytes);
    }

    private void pad(long size) throws IOException {
        int padding = (int) pad8(size);
        for (int i = 0; i < padding; i++) {
            putByte(0);
        }
    }

    private static long pad8(long size) {
        return (8 - (size % 8)) % 8;
    }

    private static int dataType(int mxClass) throws IOException {
        return switch (mxClass) {
            case MX_DOUBLE -> MI_DOUBLE;
            case MX_UINT8 -> MI_UINT8;
            case MX_CHAR -> MI_UINT16;
            case MX_INT64 -> MI_INT64;
            default -> throw new IOException("unsupported MATLAB class " + mxClass);
        };
    }

    private void flush() throws IOException {
        buffer.flip();
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        buffer.clear();
    }

    /** 完成并原子替换最终文件；成功后关闭。 */
    public void commit() throws IOException {
        if (committed) {
            return;
        }
        flush();
        channel.force(true);
        channel.close();
        AtomicFiles.replace(temp, target);
        committed = true;
    }

    @Override
    public void close() throws IOException {
        if (committed) {
            return;
        }
        try {
            channel.close();
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}

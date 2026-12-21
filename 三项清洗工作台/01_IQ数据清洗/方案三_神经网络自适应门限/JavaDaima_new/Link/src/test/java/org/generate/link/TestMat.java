package org.generate.link;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 测试用的最小 MAT v5 读取器：只解析本项目的 {@code MatV5Writer} 写出的未压缩文件。
 * 用于断言最终文件里的变量集合确实只有五类标签。
 */
public final class TestMat {

    private static final int MI_MATRIX = 14;
    private static final int MI_DOUBLE = 9;
    private static final int MI_UINT8 = 2;
    private static final int MX_COMPLEX = 0x0800;

    private final ByteBuffer buffer;
    private final Map<String, Matrix> matrices = new LinkedHashMap<>();

    public TestMat(Path file) throws IOException {
        this.buffer = ByteBuffer.wrap(Files.readAllBytes(file)).order(ByteOrder.LITTLE_ENDIAN);
        parse();
    }

    public List<String> names() {
        return List.copyOf(matrices.keySet());
    }

    public double scalar(String name) {
        double[] values = doubles(name);
        if (values.length != 1) {
            throw new AssertionError("variable " + name + " is not a scalar");
        }
        return values[0];
    }

    public double[] doubles(String name) {
        Matrix matrix = require(name);
        int count = matrix.rows * matrix.cols;
        double[] values = new double[count];
        for (int i = 0; i < count; i++) {
            values[i] = buffer.getDouble(matrix.dataOffset + i * 8);
        }
        return values;
    }

    public double[] imaginary(String name) {
        Matrix matrix = require(name);
        int count = matrix.rows * matrix.cols;
        double[] values = new double[count];
        for (int i = 0; i < count; i++) {
            values[i] = buffer.getDouble(matrix.secondOffset + i * 8);
        }
        return values;
    }

    public boolean complex(String name) {
        return require(name).complex;
    }

    public int[] uint8(String name) {
        Matrix matrix = require(name);
        int[] values = new int[matrix.rows * matrix.cols];
        for (int i = 0; i < values.length; i++) {
            values[i] = buffer.get(matrix.dataOffset + i) & 0xFF;
        }
        return values;
    }

    private Matrix require(String name) {
        Matrix matrix = matrices.get(name);
        if (matrix == null) {
            throw new AssertionError("missing MAT variable: " + name + " in " + names());
        }
        return matrix;
    }

    private void parse() {
        int pos = 128;
        while (pos + 8 <= buffer.limit()) {
            int type = buffer.getInt(pos);
            int size = buffer.getInt(pos + 4);
            if (type != MI_MATRIX) {
                pos += 8 + size;
                continue;
            }
            int end = pos + 8 + size;
            int cursor = pos + 8;
            int flags = buffer.getInt(cursor + 8);
            cursor += 16;
            int rows = buffer.getInt(cursor + 8);
            int cols = buffer.getInt(cursor + 12);
            cursor += 16;

            int nameType = buffer.getInt(cursor);
            int nameSize = buffer.getInt(cursor + 4);
            byte[] nameBytes = new byte[nameSize];
            for (int i = 0; i < nameSize; i++) {
                nameBytes[i] = buffer.get(cursor + 8 + i);
            }
            String name = new String(nameBytes, StandardCharsets.US_ASCII);
            cursor += 8 + nameSize + padding(nameSize);

            Element first = elementAt(cursor);
            int secondOffset = -1;
            if ((flags & MX_COMPLEX) != 0) {
                secondOffset = elementAt(first.next).dataOffset;
            }
            matrices.put(name, new Matrix(rows, cols, first.dataOffset, secondOffset,
                    (flags & MX_COMPLEX) != 0));
            pos = end;
        }
    }

    private Element elementAt(int pos) {
        int word = buffer.getInt(pos);
        if ((word >>> 16) != 0) {
            // 小数据元素：低 16 位是类型，高 16 位是字节数，4 字节内联数据。
            int size = word >>> 16;
            return new Element(pos + 4, pos + 8);
        }
        int type = word;
        int size = buffer.getInt(pos + 4);
        if (type != MI_DOUBLE && type != MI_UINT8 && type != 1 && type != 12) {
            throw new AssertionError("unexpected data element type " + type + " at " + pos);
        }
        return new Element(pos + 8, pos + 8 + size + padding(size));
    }

    private static int padding(int size) {
        return (8 - size % 8) % 8;
    }

    private record Element(int dataOffset, int next) {
    }

    private record Matrix(int rows, int cols, int dataOffset, int secondOffset, boolean complex) {
    }

    public static List<String> varNames(Path file) throws IOException {
        return new TestMat(file).names();
    }

    public static List<String> sortedNames(Path file) throws IOException {
        List<String> names = new ArrayList<>(varNames(file));
        names.sort(String::compareTo);
        return names;
    }
}

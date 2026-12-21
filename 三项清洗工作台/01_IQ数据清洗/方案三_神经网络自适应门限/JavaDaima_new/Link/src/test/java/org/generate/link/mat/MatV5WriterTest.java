package org.generate.link.mat;

import org.generate.link.experiment.Link4A;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MatV5WriterTest {

    @TempDir
    Path tempDir;

    @Test
    void writesStandardMatV5HeaderAndAtomicallyReplacesTarget() throws IOException {
        Path target = tempDir.resolve("sample.mat");
        try (MatV5Writer writer = new MatV5Writer(target)) {
            writer.writeUint8Vector("labels", new int[]{0, 1});
            writer.writeDoubleScalar("snrDb", 12.0);
            writer.writeChar("payloadSource", "AWGN");
            writer.writeComplexDoubleColumn("iq", new double[]{1.0, 2.0, 3.0}, new double[]{-1.0, 0.0, 1.0});
            writer.commit();
        }

        assertThat(target).exists();
        byte[] header = Files.readAllBytes(target);
        String text = new String(header, 0, 116, StandardCharsets.US_ASCII);
        assertThat(text).startsWith("MATLAB 5.0 MAT-file");
        assertThat(header[126]).isEqualTo((byte) 'I');
        assertThat(header[127]).isEqualTo((byte) 'M');
        assertThat(header.length).isGreaterThan(128);

        try (Stream<Path> files = Files.list(tempDir)) {
            assertThat(files.filter(path -> path.getFileName().toString().endsWith(".tmp"))).isEmpty();
        }
    }

    @Test
    void topLevelMatricesConsumeWholeFile() throws IOException {
        Path target = tempDir.resolve("structure.mat");
        try (MatV5Writer writer = new MatV5Writer(target)) {
            writer.writeUint8Vector("labels", new int[]{0, 1, 0});
            writer.writeChar("name", "abc");
            writer.writeCharMatrix("rows", List.of("abc", "def"), 3);
            writer.writeInt64Vector("seeds", new long[]{1L, 2L, 3L});
            writer.writeComplexDoubleColumn("iq", new double[]{1.0, 2.0}, new double[]{3.0, 4.0});
            writer.commit();
        }

        byte[] data = Files.readAllBytes(target);
        int position = 128;
        int matrices = 0;
        while (position < data.length) {
            assertThat(position + 8).isLessThanOrEqualTo(data.length);
            int type = readIntLe(data, position);
            int size = readIntLe(data, position + 4);
            assertThat(type).as("top-level type at %d", position).isEqualTo(14);
            assertThat(size).isPositive();
            position += 8 + ((size + 7) / 8) * 8;
            matrices++;
        }
        assertThat(position).isEqualTo(data.length);
        assertThat(matrices).isEqualTo(5);
    }

    @Test
    void smallPayloadUsesInlineDataElement() throws IOException {
        Path target = tempDir.resolve("small.mat");
        try (MatV5Writer writer = new MatV5Writer(target)) {
            writer.writeUint8Vector("labels", new int[]{0, 1});
            writer.commit();
        }

        byte[] data = Files.readAllBytes(target);
        // 128 字节文件头 + 矩阵标签 8 + flags 16 + dims 16 + 名称 16 之后就是 8 字节内联元素。
        int element = 128 + 8 + 16 + 16 + 16;
        int type = (data[element] & 0xFF) | ((data[element + 1] & 0xFF) << 8);
        int size = (data[element + 2] & 0xFF) | ((data[element + 3] & 0xFF) << 8);
        assertThat(type).as("miUINT8").isEqualTo(2);
        assertThat(size).as("inline length").isEqualTo(2);
        assertThat(data[element + 4]).isZero();
        assertThat(data[element + 5]).isEqualTo((byte) 1);
        assertThat(data.length).isEqualTo(element + 8);
    }

    @Test
    void nonAsciiCharIsRejected() {
        Path target = tempDir.resolve("cn.mat");
        assertThatThrownBy(() -> {
            try (MatV5Writer writer = new MatV5Writer(target)) {
                writer.writeChar("cn", "中文");
            }
        }).isInstanceOf(IOException.class).hasMessageContaining("ASCII");
        assertThat(target).doesNotExist();
    }

    @Test
    void labelConventionNamesTheFiveLabels() {
        assertThat(org.generate.link.experiment.SimLimits.LABEL_CONVENTION)
                .contains("fs", "blockSamples", "blockMs", "snrDb", "labels");
    }

    private static int readIntLe(byte[] data, int offset) {
        return (data[offset] & 0xFF)
                | ((data[offset + 1] & 0xFF) << 8)
                | ((data[offset + 2] & 0xFF) << 16)
                | ((data[offset + 3] & 0xFF) << 24);
    }

    @Test
    void closeWithoutCommitLeavesNoFinalOrTemporaryFile() throws IOException {
        Path target = tempDir.resolve("aborted.mat");
        try (MatV5Writer writer = new MatV5Writer(target)) {
            writer.writeDoubleScalar("x", 1.0);
        }

        assertThat(target).doesNotExist();
        try (Stream<Path> files = Files.list(tempDir)) {
            assertThat(files).isEmpty();
        }
    }
}

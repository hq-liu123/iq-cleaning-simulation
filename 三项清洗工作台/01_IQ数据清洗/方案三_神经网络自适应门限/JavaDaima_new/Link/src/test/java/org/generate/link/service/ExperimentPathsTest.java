package org.generate.link.service;

import org.generate.link.error.ApiException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ExperimentPathsTest {

    @TempDir
    Path tempDir;

    @Test
    void acceptsProjectRelativeAndLocalAbsolutePaths() throws IOException {
        ExperimentPaths paths = new ExperimentPaths(tempDir);

        Path relative = paths.resolveOutput("data/relative");
        assertThat(relative).isEqualTo(tempDir.resolve("data/relative").toAbsolutePath().normalize());
        assertThat(Files.isDirectory(relative)).isTrue();

        Path absoluteRoot = Files.createTempDirectory("link-absolute-");
        try {
            Path absolute = paths.resolveOutput(absoluteRoot.toString());
            assertThat(absolute).isEqualTo(absoluteRoot.toAbsolutePath().normalize());
        } finally {
            deleteTree(absoluteRoot);
        }
    }

    @Test
    void rejectsTraversalAndNetworkShares() {
        ExperimentPaths paths = new ExperimentPaths(tempDir);

        assertThatThrownBy(() -> paths.resolveOutput("../outside"))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("越出项目目录");
        assertThatThrownBy(() -> paths.resolveOutput("//server/share"))
                .isInstanceOf(ApiException.class)
                .hasMessageContaining("UNC");
    }

    private static void deleteTree(Path root) throws IOException {
        try (Stream<Path> walk = Files.walk(root)) {
            walk.sorted(Comparator.reverseOrder()).forEach(path -> {
                try {
                    Files.deleteIfExists(path);
                } catch (IOException ignored) {
                    // best-effort test cleanup
                }
            });
        }
    }
}

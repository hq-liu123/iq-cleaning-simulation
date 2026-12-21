package org.generate.link.service;

import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;

import static org.assertj.core.api.Assertions.assertThat;

class BatchIdsTest {

    @Test
    void batchIdsAreUniqueAndPathSafe() {
        Set<String> ids = new HashSet<>();
        for (int i = 0; i < 5_000; i++) {
            String id = BatchIds.next();
            assertThat(id).matches("batch-\\d{8}-\\d{6}-\\d{3}-[0-9a-f]{8}");
            assertThat(ids.add(id)).as("duplicate batch id %s", id).isTrue();
        }
    }
}

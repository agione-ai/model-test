package com.prophetech.benchmark.mocker.monitoring.model;

import java.time.Instant;
import java.util.UUID;

public record MockerMonitoringContext(
        String requestId,
        Instant startedAt,
        MockerMetricKey key
) {
    public static MockerMonitoringContext create(MockerMetricKey key) {
        return new MockerMonitoringContext(
                UUID.randomUUID().toString().replace("-", ""),
                Instant.now(),
                key
        );
    }
}

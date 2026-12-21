package com.prophetech.benchmark.mocker.monitoring.model;

public record MockerMetricKey(
        long minuteEpoch,
        String platform,
        String mockerCode,
        String model,
        String protocol,
        String accessKeyFingerprint,
        boolean stream
) {
}

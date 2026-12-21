package com.prophetech.benchmark.mocker.monitoring.model;

import java.time.Instant;

public record MockerLiveEvent(
        Instant occurredAt,
        String severity,
        String platform,
        String mockerCode,
        String model,
        String accessKeyFingerprint,
        String message
) {
}

package com.prophetech.benchmark.mocker.monitoring.dto;

public record MockerLiveEventDto(
        String occurredAt,
        String severity,
        String platform,
        String mockerCode,
        String model,
        String accessKeyFingerprint,
        String message
) {
}

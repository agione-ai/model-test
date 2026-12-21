package com.prophetech.benchmark.mocker.monitoring.dto;

public record MockerMetricTimeseriesPointDto(
        long minuteEpoch,
        String minute,
        long requestCount,
        long successCount,
        long errorCount,
        long authFailureCount,
        long interruptedCount,
        long inputTokens,
        long cacheTokens,
        long outputTokens,
        long totalTokens,
        double rpm,
        double tpm,
        double throughputTokensPerSecond,
        double errorRate,
        double avgFirstTokenLatencyMs,
        double firstTokenLatencyP95Ms,
        double firstTokenLatencyP99Ms,
        double avgCompletionLatencyMs,
        double completionLatencyP95Ms,
        double completionLatencyP99Ms
) {
}

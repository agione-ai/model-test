package com.prophetech.benchmark.mocker.monitoring.dto;

public record MockerMetricDimensionDto(
        String key,
        String label,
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
        double currentRpm,
        double currentTpm,
        double currentThroughputTokensPerSecond,
        double peakRpm,
        double peakTpm,
        double peakThroughputTokensPerSecond,
        double successRate,
        double errorRate,
        double interruptedRate,
        double avgFirstTokenLatencyMs,
        double firstTokenLatencyP95Ms,
        double firstTokenLatencyP99Ms,
        double avgCompletionLatencyMs,
        double completionLatencyP95Ms,
        double completionLatencyP99Ms
) {
}

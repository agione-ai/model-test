package com.prophetech.benchmark.mocker.monitoring.model;

public record MockerMetricSnapshot(
        MockerMetricKey key,
        long requestCount,
        long successCount,
        long errorCount,
        long authFailureCount,
        long interruptedCount,
        long inputTokens,
        long cacheTokens,
        long outputTokens,
        long totalTokens,
        long firstTokenLatencySumMs,
        long firstTokenLatencyCount,
        long firstTokenLatencyMaxMs,
        long completionLatencySumMs,
        long completionLatencyCount,
        long completionLatencyMaxMs,
        long[] firstTokenLatencyBuckets,
        long[] completionLatencyBuckets
) {
    public MockerMetricSnapshot {
        firstTokenLatencyBuckets = MockerLatencyHistogram.normalize(firstTokenLatencyBuckets);
        completionLatencyBuckets = MockerLatencyHistogram.normalize(completionLatencyBuckets);
    }

    public MockerMetricSnapshot(
            MockerMetricKey key,
            long requestCount,
            long successCount,
            long errorCount,
            long authFailureCount,
            long interruptedCount,
            long inputTokens,
            long cacheTokens,
            long outputTokens,
            long totalTokens,
            long firstTokenLatencySumMs,
            long firstTokenLatencyCount,
            long firstTokenLatencyMaxMs,
            long completionLatencySumMs,
            long completionLatencyCount,
            long completionLatencyMaxMs
    ) {
        this(
                key,
                requestCount,
                successCount,
                errorCount,
                authFailureCount,
                interruptedCount,
                inputTokens,
                cacheTokens,
                outputTokens,
                totalTokens,
                firstTokenLatencySumMs,
                firstTokenLatencyCount,
                firstTokenLatencyMaxMs,
                completionLatencySumMs,
                completionLatencyCount,
                completionLatencyMaxMs,
                MockerLatencyHistogram.emptyBuckets(),
                MockerLatencyHistogram.emptyBuckets()
        );
    }

    public boolean empty() {
        return requestCount == 0
                && successCount == 0
                && errorCount == 0
                && authFailureCount == 0
                && interruptedCount == 0
                && totalTokens == 0;
    }
}

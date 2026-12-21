package com.prophetech.benchmark.mocker.monitoring.model;

import com.prophetech.benchmark.mocker.runtime.TokenUsage;

import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

public class MockerMetricAccumulator {
    private final LongAdder requestCount = new LongAdder();
    private final LongAdder successCount = new LongAdder();
    private final LongAdder errorCount = new LongAdder();
    private final LongAdder authFailureCount = new LongAdder();
    private final LongAdder interruptedCount = new LongAdder();
    private final LongAdder inputTokens = new LongAdder();
    private final LongAdder cacheTokens = new LongAdder();
    private final LongAdder outputTokens = new LongAdder();
    private final LongAdder totalTokens = new LongAdder();
    private final LongAdder firstTokenLatencySumMs = new LongAdder();
    private final LongAdder firstTokenLatencyCount = new LongAdder();
    private final AtomicLong firstTokenLatencyMaxMs = new AtomicLong();
    private final LongAdder[] firstTokenLatencyBuckets = createBuckets();
    private final LongAdder completionLatencySumMs = new LongAdder();
    private final LongAdder completionLatencyCount = new LongAdder();
    private final AtomicLong completionLatencyMaxMs = new AtomicLong();
    private final LongAdder[] completionLatencyBuckets = createBuckets();

    public void recordRequest() {
        requestCount.increment();
    }

    public void recordAuthFailure() {
        errorCount.increment();
        authFailureCount.increment();
    }

    public void recordCompletion(TokenUsage usage, boolean success, boolean interrupted, Long firstTokenLatencyMs, Long completionLatencyMs) {
        if (success) {
            successCount.increment();
        } else {
            errorCount.increment();
        }
        if (interrupted) {
            interruptedCount.increment();
        }
        if (usage != null) {
            inputTokens.add(usage.inputTokens());
            cacheTokens.add(usage.cacheTokens());
            outputTokens.add(usage.outputTokens());
            totalTokens.add(usage.totalTokens());
        }
        addLatency(firstTokenLatencyMs, firstTokenLatencySumMs, firstTokenLatencyCount, firstTokenLatencyMaxMs, firstTokenLatencyBuckets);
        addLatency(completionLatencyMs, completionLatencySumMs, completionLatencyCount, completionLatencyMaxMs, completionLatencyBuckets);
    }

    public MockerMetricSnapshot snapshot(MockerMetricKey key) {
        return new MockerMetricSnapshot(
                key,
                requestCount.sum(),
                successCount.sum(),
                errorCount.sum(),
                authFailureCount.sum(),
                interruptedCount.sum(),
                inputTokens.sum(),
                cacheTokens.sum(),
                outputTokens.sum(),
                totalTokens.sum(),
                firstTokenLatencySumMs.sum(),
                firstTokenLatencyCount.sum(),
                firstTokenLatencyMaxMs.get(),
                completionLatencySumMs.sum(),
                completionLatencyCount.sum(),
                completionLatencyMaxMs.get(),
                snapshotBuckets(firstTokenLatencyBuckets),
                snapshotBuckets(completionLatencyBuckets)
        );
    }

    private void addLatency(Long latencyMs, LongAdder sum, LongAdder count, AtomicLong max, LongAdder[] buckets) {
        if (latencyMs == null || latencyMs < 0) {
            return;
        }
        sum.add(latencyMs);
        count.increment();
        max.accumulateAndGet(latencyMs, Math::max);
        buckets[MockerLatencyHistogram.bucketIndex(latencyMs)].increment();
    }

    private LongAdder[] createBuckets() {
        LongAdder[] buckets = new LongAdder[MockerLatencyHistogram.bucketCount()];
        for (int index = 0; index < buckets.length; index++) {
            buckets[index] = new LongAdder();
        }
        return buckets;
    }

    private long[] snapshotBuckets(LongAdder[] buckets) {
        long[] snapshot = new long[buckets.length];
        for (int index = 0; index < buckets.length; index++) {
            snapshot[index] = buckets[index].sum();
        }
        return snapshot;
    }
}

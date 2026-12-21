package com.prophetech.benchmark.mocker.monitoring.model;

import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricDimensionDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricTimeseriesPointDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricTotalsDto;

import java.time.Instant;

public class MockerMetricAggregate {
    private long requestCount;
    private long successCount;
    private long errorCount;
    private long authFailureCount;
    private long interruptedCount;
    private long inputTokens;
    private long cacheTokens;
    private long outputTokens;
    private long totalTokens;
    private long firstTokenLatencySumMs;
    private long firstTokenLatencyCount;
    private long firstTokenLatencyMaxMs;
    private long completionLatencySumMs;
    private long completionLatencyCount;
    private long completionLatencyMaxMs;
    private final long[] firstTokenLatencyBuckets = MockerLatencyHistogram.emptyBuckets();
    private final long[] completionLatencyBuckets = MockerLatencyHistogram.emptyBuckets();

    public void add(MockerMetricSnapshot snapshot) {
        requestCount += snapshot.requestCount();
        successCount += snapshot.successCount();
        errorCount += snapshot.errorCount();
        authFailureCount += snapshot.authFailureCount();
        interruptedCount += snapshot.interruptedCount();
        inputTokens += snapshot.inputTokens();
        cacheTokens += snapshot.cacheTokens();
        outputTokens += snapshot.outputTokens();
        totalTokens += snapshot.totalTokens();
        firstTokenLatencySumMs += snapshot.firstTokenLatencySumMs();
        firstTokenLatencyCount += snapshot.firstTokenLatencyCount();
        firstTokenLatencyMaxMs = Math.max(firstTokenLatencyMaxMs, snapshot.firstTokenLatencyMaxMs());
        completionLatencySumMs += snapshot.completionLatencySumMs();
        completionLatencyCount += snapshot.completionLatencyCount();
        completionLatencyMaxMs = Math.max(completionLatencyMaxMs, snapshot.completionLatencyMaxMs());
        addBuckets(firstTokenLatencyBuckets, snapshot.firstTokenLatencyBuckets());
        addBuckets(completionLatencyBuckets, snapshot.completionLatencyBuckets());
    }

    public long requestCount() {
        return requestCount;
    }

    public long totalTokens() {
        return totalTokens;
    }

    public MockerMetricTotalsDto toTotals(
            MockerMetricAggregate currentMinute,
            int rangeMinutes,
            double peakRpm,
            double peakTpm,
            long activeRequests,
            long activeStreams,
            long activeVirtualTasks
    ) {
        MockerMetricAggregate current = rateSource(currentMinute);
        return new MockerMetricTotalsDto(
                requestCount,
                successCount,
                errorCount,
                authFailureCount,
                interruptedCount,
                inputTokens,
                cacheTokens,
                outputTokens,
                totalTokens,
                perMinute(requestCount, rangeMinutes),
                perMinute(totalTokens, rangeMinutes),
                perSecond(totalTokens, rangeMinutes),
                current.requestCount,
                current.totalTokens,
                current.totalTokens / 60.0,
                peakRpm,
                peakTpm,
                peakTpm / 60.0,
                percent(successCount, requestCount),
                percent(errorCount, requestCount),
                percent(interruptedCount, requestCount),
                average(firstTokenLatencySumMs, firstTokenLatencyCount),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.95),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.99),
                firstTokenLatencyMaxMs,
                average(completionLatencySumMs, completionLatencyCount),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.95),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.99),
                completionLatencyMaxMs,
                activeRequests,
                activeStreams,
                activeVirtualTasks
        );
    }

    public MockerMetricDimensionDto toDimension(
            String key,
            String label,
            MockerMetricAggregate currentMinute,
            int rangeMinutes,
            double peakRpm,
            double peakTpm
    ) {
        MockerMetricAggregate current = rateSource(currentMinute);
        return new MockerMetricDimensionDto(
                key,
                label,
                requestCount,
                successCount,
                errorCount,
                authFailureCount,
                interruptedCount,
                inputTokens,
                cacheTokens,
                outputTokens,
                totalTokens,
                perMinute(requestCount, rangeMinutes),
                perMinute(totalTokens, rangeMinutes),
                perSecond(totalTokens, rangeMinutes),
                current.requestCount,
                current.totalTokens,
                current.totalTokens / 60.0,
                peakRpm,
                peakTpm,
                peakTpm / 60.0,
                percent(successCount, requestCount),
                percent(errorCount, requestCount),
                percent(interruptedCount, requestCount),
                average(firstTokenLatencySumMs, firstTokenLatencyCount),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.95),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.99),
                average(completionLatencySumMs, completionLatencyCount),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.95),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.99)
        );
    }

    public MockerMetricTimeseriesPointDto toPoint(long minuteEpoch) {
        return new MockerMetricTimeseriesPointDto(
                minuteEpoch,
                Instant.ofEpochSecond(minuteEpoch).toString(),
                requestCount,
                successCount,
                errorCount,
                authFailureCount,
                interruptedCount,
                inputTokens,
                cacheTokens,
                outputTokens,
                totalTokens,
                requestCount,
                totalTokens,
                totalTokens / 60.0,
                percent(errorCount, requestCount),
                average(firstTokenLatencySumMs, firstTokenLatencyCount),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.95),
                percentileLatency(firstTokenLatencyBuckets, firstTokenLatencyCount, firstTokenLatencyMaxMs, 0.99),
                average(completionLatencySumMs, completionLatencyCount),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.95),
                percentileLatency(completionLatencyBuckets, completionLatencyCount, completionLatencyMaxMs, 0.99)
        );
    }

    private MockerMetricAggregate rateSource(MockerMetricAggregate currentMinute) {
        return currentMinute == null ? new MockerMetricAggregate() : currentMinute;
    }

    private double percent(long value, long total) {
        return total <= 0 ? 0 : (value * 100.0) / total;
    }

    private double average(long sum, long count) {
        return count <= 0 ? 0 : sum / (double) count;
    }

    private double perMinute(long value, int rangeMinutes) {
        return rangeMinutes <= 0 ? 0 : value / (double) rangeMinutes;
    }

    private double perSecond(long value, int rangeMinutes) {
        return rangeMinutes <= 0 ? 0 : value / (rangeMinutes * 60.0);
    }

    private void addBuckets(long[] target, long[] source) {
        long[] normalized = MockerLatencyHistogram.normalize(source);
        for (int index = 0; index < target.length; index++) {
            target[index] += normalized[index];
        }
    }

    private double percentileLatency(long[] buckets, long latencyCount, long latencyMaxMs, double percentile) {
        if (latencyCount <= 0) {
            return 0;
        }
        long[] normalized = MockerLatencyHistogram.normalize(buckets);
        long histogramCount = MockerLatencyHistogram.count(normalized);
        if (histogramCount < latencyCount && latencyMaxMs > 0) {
            // 迁移前的历史 rollup 没有延迟分布，只能将缺失样本保守归入最大延迟所在桶。
            normalized[MockerLatencyHistogram.bucketIndex(latencyMaxMs)] += latencyCount - histogramCount;
            histogramCount = latencyCount;
        }
        if (histogramCount <= 0) {
            return latencyMaxMs;
        }
        return MockerLatencyHistogram.percentile(normalized, histogramCount, percentile);
    }
}

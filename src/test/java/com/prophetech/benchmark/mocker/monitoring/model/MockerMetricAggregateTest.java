package com.prophetech.benchmark.mocker.monitoring.model;

import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricDimensionDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricTotalsDto;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MockerMetricAggregateTest {

    @Test
    void totalsUseWindowAverageRatesAndExposeCurrentAndPeakRates() {
        MockerMetricAggregate window = new MockerMetricAggregate();
        MockerMetricAggregate currentMinute = new MockerMetricAggregate();
        window.add(snapshot(1_000L, 120, 100, 20, 6_000));
        MockerMetricSnapshot current = snapshot(1_060L, 5, 4, 1, 900);
        window.add(current);
        currentMinute.add(current);

        MockerMetricTotalsDto totals = window.toTotals(currentMinute, 30, 120, 6_000, 1, 2, 3);

        assertEquals(125, totals.requestCount());
        assertEquals(6_900, totals.totalTokens());
        assertEquals(125 / 30.0, totals.rpm(), 0.0001);
        assertEquals(6_900 / 30.0, totals.tpm(), 0.0001);
        assertEquals(6_900 / 1_800.0, totals.throughputTokensPerSecond(), 0.0001);
        assertEquals(5.0, totals.currentRpm());
        assertEquals(900.0, totals.currentTpm());
        assertEquals(120.0, totals.peakRpm());
        assertEquals(6_000.0, totals.peakTpm());
        assertEquals(1, totals.activeRequests());
        assertEquals(2, totals.activeStreams());
        assertEquals(3, totals.activeVirtualTasks());
    }

    @Test
    void dimensionUsesWindowAverageRatesAndExposeCurrentAndPeakRates() {
        MockerMetricAggregate window = new MockerMetricAggregate();
        MockerMetricAggregate currentMinute = new MockerMetricAggregate();
        window.add(snapshot(1_000L, 60, 60, 0, 3_000));
        MockerMetricSnapshot current = snapshot(1_060L, 7, 6, 1, 1_200);
        window.add(current);
        currentMinute.add(current);

        MockerMetricDimensionDto dimension = window.toDimension("mocker", "mocker", currentMinute, 15, 60, 3_000);

        assertEquals(67, dimension.requestCount());
        assertEquals(4_200, dimension.totalTokens());
        assertEquals(67 / 15.0, dimension.rpm(), 0.0001);
        assertEquals(4_200 / 15.0, dimension.tpm(), 0.0001);
        assertEquals(4_200 / 900.0, dimension.throughputTokensPerSecond(), 0.0001);
        assertEquals(7.0, dimension.currentRpm());
        assertEquals(1_200.0, dimension.currentTpm());
        assertEquals(60.0, dimension.peakRpm());
        assertEquals(3_000.0, dimension.peakTpm());
    }

    @Test
    void percentilesUseLatencyHistogramBuckets() {
        MockerMetricAggregate window = new MockerMetricAggregate();
        long[] firstTokenBuckets = MockerLatencyHistogram.emptyBuckets();
        firstTokenBuckets[MockerLatencyHistogram.bucketIndex(100)] = 90;
        firstTokenBuckets[MockerLatencyHistogram.bucketIndex(500)] = 9;
        firstTokenBuckets[MockerLatencyHistogram.bucketIndex(2_000)] = 1;
        window.add(snapshotWithLatency(1_000L, 100, 100, 0, 30_000, firstTokenBuckets));

        MockerMetricTotalsDto totals = window.toTotals(new MockerMetricAggregate(), 10, 100, 30_000, 0, 0, 0);

        assertEquals(500.0, totals.firstTokenLatencyP95Ms());
        assertEquals(500.0, totals.firstTokenLatencyP99Ms());
        assertEquals(2_000, totals.maxFirstTokenLatencyMs());
    }

    private MockerMetricSnapshot snapshot(long minuteEpoch, long requests, long success, long errors, long tokens) {
        return new MockerMetricSnapshot(
                new MockerMetricKey(minuteEpoch, "unknown", "0001", "mocker", "OPENAI_CHAT_COMPLETIONS", "anonymous", true),
                requests,
                success,
                errors,
                0,
                0,
                0,
                0,
                tokens,
                tokens,
                0,
                0,
                0,
                0,
                0,
                0
        );
    }

    private MockerMetricSnapshot snapshotWithLatency(
            long minuteEpoch,
            long requests,
            long success,
            long errors,
            long tokens,
            long[] firstTokenBuckets
    ) {
        return new MockerMetricSnapshot(
                new MockerMetricKey(minuteEpoch, "unknown", "0001", "mocker", "OPENAI_CHAT_COMPLETIONS", "anonymous", true),
                requests,
                success,
                errors,
                0,
                0,
                0,
                0,
                tokens,
                tokens,
                110_000,
                100,
                2_000,
                0,
                0,
                0,
                firstTokenBuckets,
                MockerLatencyHistogram.emptyBuckets()
        );
    }
}

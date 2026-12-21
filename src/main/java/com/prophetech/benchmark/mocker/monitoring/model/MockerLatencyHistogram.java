package com.prophetech.benchmark.mocker.monitoring.model;

import java.util.Arrays;

public final class MockerLatencyHistogram {
    private static final long[] BUCKET_UPPER_BOUNDS_MS = {
            100L, 250L, 500L, 1_000L, 2_000L, 5_000L,
            10_000L, 15_000L, 30_000L, 60_000L, 120_000L, 300_000L
    };

    private MockerLatencyHistogram() {
    }

    public static int bucketCount() {
        return BUCKET_UPPER_BOUNDS_MS.length;
    }

    public static long upperBoundAt(int index) {
        return BUCKET_UPPER_BOUNDS_MS[index];
    }

    public static int bucketIndex(long latencyMs) {
        for (int index = 0; index < BUCKET_UPPER_BOUNDS_MS.length; index++) {
            if (latencyMs <= BUCKET_UPPER_BOUNDS_MS[index]) {
                return index;
            }
        }
        return BUCKET_UPPER_BOUNDS_MS.length - 1;
    }

    public static int bucketIndexByUpperBound(long upperBoundMs) {
        for (int index = 0; index < BUCKET_UPPER_BOUNDS_MS.length; index++) {
            if (BUCKET_UPPER_BOUNDS_MS[index] == upperBoundMs) {
                return index;
            }
        }
        return bucketIndex(upperBoundMs);
    }

    public static long[] emptyBuckets() {
        return new long[BUCKET_UPPER_BOUNDS_MS.length];
    }

    public static long[] normalize(long[] buckets) {
        long[] normalized = emptyBuckets();
        if (buckets == null) {
            return normalized;
        }
        System.arraycopy(buckets, 0, normalized, 0, Math.min(buckets.length, normalized.length));
        return normalized;
    }

    public static long count(long[] buckets) {
        return Arrays.stream(normalize(buckets)).sum();
    }

    public static double percentile(long[] buckets, long totalCount, double percentile) {
        if (totalCount <= 0) {
            return 0;
        }
        long threshold = Math.max(1L, (long) Math.ceil(totalCount * percentile));
        long accumulated = 0;
        long[] normalized = normalize(buckets);
        for (int index = 0; index < normalized.length; index++) {
            accumulated += normalized[index];
            if (accumulated >= threshold) {
                return BUCKET_UPPER_BOUNDS_MS[index];
            }
        }
        return BUCKET_UPPER_BOUNDS_MS[BUCKET_UPPER_BOUNDS_MS.length - 1];
    }
}

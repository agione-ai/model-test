package com.prophetech.benchmark.mocker.service;

import com.prophetech.benchmark.mocker.dto.DistributionBucketDto;

import java.util.List;

public final class MockerDefaults {
    public static final String STREAM_PACING_MODE = "TOKEN_RATE";
    public static final long MIN_CHUNK_INTERVAL_MS = 80;
    public static final long MAX_CHUNK_INTERVAL_MS = 250;

    private MockerDefaults() {
    }

    public static List<DistributionBucketDto> firstTokenLatency() {
        return List.of(
                new DistributionBucketDto(60, 1_000, 3_000, "SUCCESS"),
                new DistributionBucketDto(30, 4_000, 30_000, "SUCCESS"),
                new DistributionBucketDto(9, 31_000, 60_000, "SUCCESS"),
                new DistributionBucketDto(1, 1_000, 3_000, "ERROR")
        );
    }

    public static List<DistributionBucketDto> completionLatency() {
        return List.of(
                new DistributionBucketDto(60, 3_000, 5_000, "SUCCESS"),
                new DistributionBucketDto(30, 6_000, 60_000, "SUCCESS"),
                new DistributionBucketDto(9, 61_000, 120_000, "SUCCESS"),
                new DistributionBucketDto(1, 3_000, 120_000, "ERROR")
        );
    }

    public static List<DistributionBucketDto> outputTokens() {
        return List.of(
                new DistributionBucketDto(60, 10_000, 30_000, "SUCCESS"),
                new DistributionBucketDto(30, 30_001, 100_000, "SUCCESS"),
                new DistributionBucketDto(10, 100_001, 1_000_000, "SUCCESS")
        );
    }
}

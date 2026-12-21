package com.prophetech.benchmark.mocker.model;

public record DistributionBucket(
        int weight,
        long min,
        long max,
        DistributionOutcome outcome
) {
}

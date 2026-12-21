package com.prophetech.benchmark.model.dto;

import com.prophetech.benchmark.model.BenchmarkSummary;

public record ConcurrentComparisonDto(
        BenchmarkSummary endpointA,
        BenchmarkSummary endpointB
) {
}

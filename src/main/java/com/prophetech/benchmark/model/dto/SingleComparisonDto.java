package com.prophetech.benchmark.model.dto;

import com.prophetech.benchmark.model.RequestMetrics;

public record SingleComparisonDto(
        RequestMetrics endpointA,
        RequestMetrics endpointB
) {
}

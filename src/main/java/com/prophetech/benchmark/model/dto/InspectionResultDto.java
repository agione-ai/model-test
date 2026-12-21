package com.prophetech.benchmark.model.dto;

import com.prophetech.benchmark.model.RequestMetrics;

import java.util.List;

public record InspectionResultDto(
        int totalCount,
        int successCount,
        int failureCount,
        List<RequestMetrics> items
) {
}

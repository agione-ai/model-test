package com.prophetech.benchmark.model.dto;

public record BenchmarkResultDto(
        String taskType,
        SingleComparisonDto single,
        ConcurrentComparisonDto concurrent,
        InspectionResultDto inspection,
        String csvDownloadPath
) {
}

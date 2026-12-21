package com.prophetech.benchmark.model.dto;

import java.time.Instant;

public record BenchmarkTaskResponseDto(
        String taskId,
        String taskType,
        String status,
        Instant createdAt,
        Instant startedAt,
        Instant finishedAt,
        String errorMessage,
        Object request,
        BenchmarkResultDto result
) {
}

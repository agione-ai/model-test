package com.prophetech.benchmark.model.dto;

import com.prophetech.benchmark.model.RequestMetrics;

public record TaskEventDto(
        String event,
        String taskId,
        String taskType,
        String endpoint,
        String status,
        RequestMetrics payload,
        String message
) {
}

package com.prophetech.benchmark.model.dto;

import java.time.Instant;

public record TaskHistoryItemDto(
        String taskId,
        String taskType,
        String status,
        Instant createdAt,
        String endpointAName,
        String endpointAModel,
        String endpointBName,
        String endpointBModel,
        String promptPreview,
        String csvDownloadPath
) {
}

package com.prophetech.benchmark.mocker.dto;

import java.util.List;

public record ModelMockerItemDto(
        String code,
        String name,
        String protocol,
        String model,
        String accessKeyMode,
        List<String> accessKeyMasked,
        List<DistributionBucketDto> firstTokenLatency,
        List<DistributionBucketDto> completionLatency,
        List<DistributionBucketDto> outputTokens,
        String streamPacingMode,
        long minChunkIntervalMs,
        long maxChunkIntervalMs,
        String samplePath,
        boolean enabled,
        String requestBasePath,
        String createdAt,
        String updatedAt
) {
}

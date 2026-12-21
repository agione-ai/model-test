package com.prophetech.benchmark.mocker.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public record ModelMockerUpsertRequestDto(
        String code,
        @NotBlank String name,
        @NotBlank String protocol,
        @NotBlank String model,
        @NotBlank String accessKeyMode,
        List<String> accessKeys,
        @Valid @NotEmpty List<DistributionBucketDto> firstTokenLatency,
        @Valid @NotEmpty List<DistributionBucketDto> completionLatency,
        @Valid @NotEmpty List<DistributionBucketDto> outputTokens,
        String streamPacingMode,
        Long minChunkIntervalMs,
        Long maxChunkIntervalMs,
        @NotBlank String samplePath,
        boolean enabled
) {
}

package com.prophetech.benchmark.mocker.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record DistributionBucketDto(
        @Min(1) int weight,
        @Min(0) long min,
        @Min(0) long max,
        @NotBlank String outcome
) {
}

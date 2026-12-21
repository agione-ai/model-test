package com.prophetech.benchmark.model.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public record InspectionRequestDto(
        @NotEmpty List<String> modelIds,
        @NotBlank String prompt,
        @Min(1) int maxTokens,
        @Min(1) int maxParallelism,
        @Min(1) long connectTimeoutSeconds,
        @Min(1) long readTimeoutSeconds,
        @Min(1) long writeTimeoutSeconds
) {
}

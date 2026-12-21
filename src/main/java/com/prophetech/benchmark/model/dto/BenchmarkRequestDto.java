package com.prophetech.benchmark.model.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record BenchmarkRequestDto(
        @Valid @NotNull EndpointRequestDto endpointA,
        @Valid @NotNull EndpointRequestDto endpointB,
        @NotBlank String prompt,
        @Min(1) int maxTokens,
        @Min(1) int concurrency,
        @Min(1) long connectTimeoutSeconds,
        @Min(1) long readTimeoutSeconds,
        @Min(1) long writeTimeoutSeconds
) {
}

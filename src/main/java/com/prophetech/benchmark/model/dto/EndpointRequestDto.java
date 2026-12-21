package com.prophetech.benchmark.model.dto;

import jakarta.validation.constraints.NotBlank;

public record EndpointRequestDto(
        @NotBlank String name,
        @NotBlank String baseUrl,
        String apiKey,
        @NotBlank String model,
        String protocol,
        String authMode,
        String requestPath,
        String requestHeaders,
        String requestBody,
        String modelRegistryId
) {
}

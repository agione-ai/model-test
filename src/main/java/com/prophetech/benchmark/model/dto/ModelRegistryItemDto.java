package com.prophetech.benchmark.model.dto;

public record ModelRegistryItemDto(
        String modelId,
        String name,
        String baseUrl,
        String apiKeyMasked,
        boolean apiKeyConfigured,
        String model,
        String protocol,
        String authMode,
        String requestPath,
        String requestHeaders,
        String requestBody,
        boolean enabled,
        String createdAt,
        String updatedAt
) {
}

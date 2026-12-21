package com.prophetech.benchmark.model;

public record RequestMetrics(
        String scenario,
        String endpointName,
        int requestIndex,
        boolean success,
        boolean connectionReused,
        Long connectionTimeMs,
        long ttftMs,
        long totalTimeMs,
        int inputTokens,
        int outputTokens,
        String errorMessage,
        String requestStartedAt,
        String firstTokenAt,
        String finishedAt,
        String requestUrl,
        String requestHeaders,
        String requestBody,
        String responseProtocolText,
        String responseProtocolPreview,
        boolean responseProtocolTruncated,
        String responseFormatHint,
        String rawOutputText,
        String rawOutputPreview,
        boolean rawOutputTruncated,
        String outputFormatHint,
        Integer httpStatusCode,
        String errorCode,
        String errorBodyPreview
) {
}

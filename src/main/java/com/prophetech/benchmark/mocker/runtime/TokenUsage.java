package com.prophetech.benchmark.mocker.runtime;

public record TokenUsage(
        int inputTokens,
        int cacheTokens,
        int outputTokens
) {
    public TokenUsage {
        inputTokens = Math.max(0, inputTokens);
        cacheTokens = Math.min(inputTokens, Math.max(0, cacheTokens));
        outputTokens = Math.max(0, outputTokens);
    }

    public int uncachedInputTokens() {
        return Math.max(0, inputTokens - cacheTokens);
    }

    public int totalTokens() {
        return inputTokens + outputTokens;
    }
}

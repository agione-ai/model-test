package com.prophetech.benchmark.mocker.runtime;

public record TokenUsage(
        int inputTokens,
        int cacheTokens,
        int outputTokens,
        int cacheCreationTokens
) {
    public TokenUsage(int inputTokens, int cacheTokens, int outputTokens) {
        this(inputTokens, cacheTokens, outputTokens, 0);
    }

    public TokenUsage {
        inputTokens = Math.max(0, inputTokens);
        cacheTokens = Math.min(inputTokens, Math.max(0, cacheTokens));
        outputTokens = Math.max(0, outputTokens);
        cacheCreationTokens = Math.min(inputTokens - cacheTokens, Math.max(0, cacheCreationTokens));
    }

    public int uncachedInputTokens() {
        return inputTokens - cacheTokens - cacheCreationTokens;
    }

    public int totalTokens() {
        return inputTokens + outputTokens;
    }
}

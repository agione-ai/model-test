package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.fixture.ToolFixtureContract;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;

import java.time.Instant;
import java.util.UUID;

public record MockCompletionPlan(
        String id,
        long createdEpochSeconds,
        ModelMockerConfig config,
        JSONObject requestBody,
        MockerSample sample,
        String outputText,
        TokenUsage usage,
        long firstTokenDelayMs,
        long completionDelayMs,
        boolean firstTokenError,
        boolean completionError,
        int contentChunkCount,
        boolean stream,
        boolean includeToolCalls
) {
    public boolean toolFixture() { return ToolFixtureContract.reserved(config.code()); }

    public static String newId(String prefix) {
        return prefix + "-" + UUID.randomUUID().toString().replace("-", "");
    }

    public static long nowEpochSeconds() {
        return Instant.now().getEpochSecond();
    }
}

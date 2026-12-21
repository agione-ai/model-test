package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.SampledValue;
import org.springframework.stereotype.Component;

import java.util.concurrent.ThreadLocalRandom;

@Component
public class MockCompletionPlanner {
    private final DistributionSampler sampler;
    private final MockerSampleRepository sampleRepository;
    private final SampleTextGenerator textGenerator;
    private final TokenEstimator tokenEstimator;

    public MockCompletionPlanner(
            DistributionSampler sampler,
            MockerSampleRepository sampleRepository,
            SampleTextGenerator textGenerator,
            TokenEstimator tokenEstimator
    ) {
        this.sampler = sampler;
        this.sampleRepository = sampleRepository;
        this.textGenerator = textGenerator;
        this.tokenEstimator = tokenEstimator;
    }

    public MockCompletionPlan plan(ModelMockerConfig config, String requestBodyText) {
        JSONObject requestBody = parseRequestBody(requestBodyText);
        SampledValue firstToken = sampler.sample(config.firstTokenLatency());
        SampledValue completion = sampler.sample(config.completionLatency());
        SampledValue outputTokens = sampler.sample(config.outputTokens());
        MockerSample sample = sampleRepository.load(config.samplePath());
        int inputTokens = tokenEstimator.estimateInputTokens(requestBody);
        int cacheTokens = tokenEstimator.estimateCacheTokens(requestBody, inputTokens);
        int plannedOutputTokens = Math.max(1, Math.toIntExact(Math.min(Integer.MAX_VALUE, outputTokens.value())));
        String outputText = textGenerator.generate(sample, plannedOutputTokens);
        boolean includeToolCalls = requestBody.containsKey("tools") && !sample.safeToolCalls().isEmpty();
        int contentChunkCount = contentChunkCount(config, firstToken.value(), completion.value(), plannedOutputTokens);

        return new MockCompletionPlan(
                MockCompletionPlan.newId("mock"),
                MockCompletionPlan.nowEpochSeconds(),
                config,
                requestBody,
                sample,
                outputText,
                new TokenUsage(inputTokens, cacheTokens, plannedOutputTokens),
                firstToken.value(),
                Math.max(completion.value(), firstToken.value()),
                firstToken.error(),
                completion.error(),
                contentChunkCount,
                requestBody.getBooleanValue("stream"),
                includeToolCalls
        );
    }

    private JSONObject parseRequestBody(String requestBodyText) {
        if (requestBodyText == null || requestBodyText.isBlank()) {
            return new JSONObject();
        }
        try {
            return JSON.parseObject(requestBodyText);
        } catch (Exception e) {
            throw new IllegalArgumentException("Request body must be valid JSON.");
        }
    }

    private int contentChunkCount(ModelMockerConfig config, long firstTokenDelayMs, long completionDelayMs, int outputTokens) {
        long remainingDelay = Math.max(0, completionDelayMs - firstTokenDelayMs);
        if (remainingDelay == 0) {
            return 1;
        }
        if (config.streamPacingMode().name().equals("EVEN_DURATION")) {
            return Math.min(600, Math.max(20, Math.max(1, outputTokens / 200)));
        }
        long minInterval = Math.max(1, config.minChunkIntervalMs());
        long maxInterval = Math.max(minInterval, config.maxChunkIntervalMs());
        long targetInterval = nextLongInclusive(minInterval, maxInterval);
        long byTime = Math.max(1, remainingDelay / targetInterval);
        // token 越多，单个 chunk 可承载更多 token，避免短耗时场景出现毫秒级刷屏。
        long byTokenCeiling = Math.max(1, outputTokens / 24);
        return Math.toIntExact(Math.min(1_200, Math.min(byTime, byTokenCeiling)));
    }

    private long nextLongInclusive(long min, long max) {
        if (max <= min) {
            return min;
        }
        return ThreadLocalRandom.current().nextLong(min, max + 1);
    }
}

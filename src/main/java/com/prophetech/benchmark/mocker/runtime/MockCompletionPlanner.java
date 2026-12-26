package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.fixture.ExpandedFixture;
import com.prophetech.benchmark.mocker.fixture.FeatureFixture;
import com.prophetech.benchmark.mocker.fixture.ToolFixtureContract;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.SampledValue;
import org.springframework.stereotype.Component;

import java.util.List;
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
        return plan(config, parseRequestBody(requestBodyText), null, null, null);
    }

    MockCompletionPlan planFixture(ModelMockerConfig config, JSONObject requestBody, ToolFixtureContract.Decision fixture) {
        return plan(config, requestBody, fixture.sample(), fixture.text(), null);
    }

    MockCompletionPlan planHeaderFixture(ModelMockerConfig config, JSONObject requestBody, String marker) {
        return plan(config, requestBody, new MockerSample("header-contract", config.protocol().name(),
                List.of(marker), List.of()), marker, null);
    }

    MockCompletionPlan planFeature(ModelMockerConfig config, JSONObject requestBody, FeatureFixture.Decision feature) {
        return plan(config, requestBody, new MockerSample("feature-contract", config.protocol().name(),
                List.of(feature.text()), List.of()), feature.text(), feature.usage());
    }

    MockCompletionPlan planExpanded(ModelMockerConfig config, JSONObject requestBody, ExpandedFixture fixture) {
        return plan(config, requestBody, new MockerSample("expanded-contract", config.protocol().name(),
                List.of(fixture.text()), fixture.tools()), fixture.text(), null);
    }

    private MockCompletionPlan plan(ModelMockerConfig config, JSONObject requestBody, MockerSample fixtureSample,
            String fixtureText, TokenUsage fixtureUsage) {
        SampledValue firstToken = sampler.sample(config.firstTokenLatency());
        SampledValue completion = sampler.sample(config.completionLatency());
        SampledValue outputTokens = sampler.sample(config.outputTokens());
        MockerSample sample = fixtureSample == null ? sampleRepository.load(config.samplePath()) : fixtureSample;
        int inputTokens = tokenEstimator.estimateInputTokens(requestBody);
        int cacheTokens = tokenEstimator.estimateCacheTokens(requestBody, inputTokens);
        int plannedOutputTokens = Math.max(1, Math.toIntExact(Math.min(Integer.MAX_VALUE, outputTokens.value())));
        String outputText = fixtureText == null ? textGenerator.generate(sample, plannedOutputTokens) : fixtureText;
        boolean includeToolCalls = (fixtureSample != null || requestBody.containsKey("tools")) && !sample.safeToolCalls().isEmpty();
        int contentChunkCount = contentChunkCount(config, firstToken.value(), completion.value(), plannedOutputTokens);

        return new MockCompletionPlan(
                MockCompletionPlan.newId("mock"),
                MockCompletionPlan.nowEpochSeconds(),
                config,
                requestBody,
                sample,
                outputText,
                fixtureUsage == null ? new TokenUsage(inputTokens, cacheTokens, plannedOutputTokens) : fixtureUsage,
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
        if (config.streamPacingMode() == com.prophetech.benchmark.mocker.model.StreamPacingMode.FIXED_CHUNKS) {
            // 静态基准压测模式：即便延迟为 0ms 也按配置的分片数突发输出，便于测量网关逐帧 SSE 转发开销。
            long rawMin = config.minChunkIntervalMs();
            long rawMax = config.maxChunkIntervalMs();
            if (rawMin <= 0 && rawMax <= 0) {
                return 32;
            }
            long minChunks = Math.max(1, rawMin);
            long maxChunks = Math.max(minChunks, rawMax);
            long sampled = nextLongInclusive(minChunks, maxChunks);
            return Math.toIntExact(Math.min(1_200, Math.max(1, sampled)));
        }
        long remainingDelay = Math.max(0, completionDelayMs - firstTokenDelayMs);
        if (remainingDelay == 0) {
            return 1;
        }
        if (config.streamPacingMode() == com.prophetech.benchmark.mocker.model.StreamPacingMode.EVEN_DURATION) {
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

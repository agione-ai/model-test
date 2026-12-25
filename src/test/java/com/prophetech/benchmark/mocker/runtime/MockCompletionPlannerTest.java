package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.DistributionBucket;
import com.prophetech.benchmark.mocker.model.DistributionOutcome;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MockCompletionPlannerTest {

    private final MockCompletionPlanner planner = new MockCompletionPlanner(
            new DistributionSampler(),
            new MockerSampleRepository(),
            new SampleTextGenerator(),
            new TokenEstimator()
    );

    @Test
    void fixedChunksEmitsConfiguredChunksEvenWhenZeroDelay() {
        ModelMockerConfig config = config(StreamPacingMode.FIXED_CHUNKS, 0, 0, 200, 200, 2048);
        MockCompletionPlan plan = planner.plan(config, "{\"model\":\"static-burst\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}");

        assertEquals(0L, plan.firstTokenDelayMs());
        assertEquals(0L, plan.completionDelayMs());
        assertEquals(200, plan.contentChunkCount());
    }

    @Test
    void fixedChunksDefaultsTo32WhenMinAndMaxAreZero() {
        ModelMockerConfig config = config(StreamPacingMode.FIXED_CHUNKS, 0, 0, 0, 0, 256);
        MockCompletionPlan plan = planner.plan(config, "{\"model\":\"static-default\",\"stream\":true}");

        assertEquals(32, plan.contentChunkCount());
    }

    @Test
    void tokenRatePreservesSingleChunkWhenZeroRemainingDelay() {
        ModelMockerConfig config = config(StreamPacingMode.TOKEN_RATE, 0, 0, 40, 40, 256);
        MockCompletionPlan plan = planner.plan(config, "{\"model\":\"legacy\",\"stream\":true}");

        assertEquals(1, plan.contentChunkCount());
    }

    private ModelMockerConfig config(
            StreamPacingMode mode,
            long firstMs,
            long totalMs,
            long minChunk,
            long maxChunk,
            long outputTokens
    ) {
        return new ModelMockerConfig(
                "92001",
                "Static Chat 0ms",
                MockerProtocol.OPENAI_CHAT_COMPLETIONS,
                "static-chat-0ms",
                AccessKeyMode.ANY,
                List.of(),
                List.of(new DistributionBucket(100, firstMs, firstMs, DistributionOutcome.SUCCESS)),
                List.of(new DistributionBucket(100, totalMs, totalMs, DistributionOutcome.SUCCESS)),
                List.of(new DistributionBucket(100, outputTokens, outputTokens, DistributionOutcome.SUCCESS)),
                mode,
                minChunk,
                maxChunk,
                "mocker-samples/openai-chat-rich.json",
                true
        );
    }
}

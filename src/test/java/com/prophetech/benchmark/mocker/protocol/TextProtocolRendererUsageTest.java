package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerSample;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TextProtocolRendererUsageTest {
    @Test
    void openAiChatUsageIncludesCachedTokens() {
        MockCompletionPlan plan = plan(MockerProtocol.OPENAI_CHAT_COMPLETIONS);
        OpenAiChatRenderer renderer = new OpenAiChatRenderer();

        JSONObject usage = renderer.nonStream(plan).getJSONObject("usage");
        assertOpenAiUsage(usage);

        List<SseFrame> frames = renderer.stream(plan);
        JSONObject finalChunk = JSON.parseObject(frames.get(frames.size() - 2).data());
        assertOpenAiUsage(finalChunk.getJSONObject("usage"));
    }

    @Test
    void openAiResponsesUsageIncludesCachedTokens() {
        MockCompletionPlan plan = plan(MockerProtocol.OPENAI_RESPONSES);
        OpenAiResponsesRenderer renderer = new OpenAiResponsesRenderer();

        JSONObject usage = renderer.nonStream(plan).getJSONObject("usage");
        assertEquals(2_006, usage.getIntValue("input_tokens"));
        assertEquals(1_920, usage.getJSONObject("input_tokens_details").getIntValue("cached_tokens"));
        assertEquals(300, usage.getIntValue("output_tokens"));

        List<SseFrame> frames = renderer.stream(plan);
        JSONObject completed = JSON.parseObject(frames.get(frames.size() - 1).data());
        JSONObject streamUsage = completed.getJSONObject("response").getJSONObject("usage");
        assertEquals(1_920, streamUsage.getJSONObject("input_tokens_details").getIntValue("cached_tokens"));
    }

    @Test
    void anthropicUsageSeparatesBillableAndCacheReadTokens() {
        MockCompletionPlan plan = plan(MockerProtocol.ANTHROPIC_MESSAGES);
        AnthropicMessagesRenderer renderer = new AnthropicMessagesRenderer();

        assertAnthropicUsage(renderer.nonStream(plan).getJSONObject("usage"), 300);

        JSONObject messageStart = JSON.parseObject(renderer.stream(plan).get(0).data());
        assertAnthropicUsage(messageStart.getJSONObject("message").getJSONObject("usage"), 1);
    }

    private void assertOpenAiUsage(JSONObject usage) {
        assertEquals(2_006, usage.getIntValue("prompt_tokens"));
        assertEquals(1_920, usage.getJSONObject("prompt_tokens_details").getIntValue("cached_tokens"));
        assertEquals(300, usage.getIntValue("completion_tokens"));
    }

    private void assertAnthropicUsage(JSONObject usage, int outputTokens) {
        assertEquals(86, usage.getIntValue("input_tokens"));
        assertEquals(0, usage.getIntValue("cache_creation_input_tokens"));
        assertEquals(1_920, usage.getIntValue("cache_read_input_tokens"));
        assertEquals(outputTokens, usage.getIntValue("output_tokens"));
    }

    private MockCompletionPlan plan(MockerProtocol protocol) {
        ModelMockerConfig config = new ModelMockerConfig(
                "test",
                "Test Mocker",
                protocol,
                "mocker-text",
                AccessKeyMode.ANY,
                List.of(),
                List.of(),
                List.of(),
                List.of(),
                StreamPacingMode.TOKEN_RATE,
                0,
                0,
                "mocker-samples/openai-chat-rich.json",
                true
        );
        return new MockCompletionPlan(
                "mock-text",
                1_700_000_000L,
                config,
                JSONObject.of("stream", true),
                new MockerSample("sample", protocol.name(), List.of("ok"), List.of()),
                "ok",
                new TokenUsage(2_006, 1_920, 300),
                0,
                0,
                false,
                false,
                1,
                true,
                false
        );
    }
}

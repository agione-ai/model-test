package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerSample;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.List;
import java.util.stream.IntStream;

import static org.assertj.core.api.Assertions.assertThat;

class ResponsesFixtureStreamTest {
    @ParameterizedTest
    @ValueSource(booleans = {true, false})
    void completesEachItemAndContentPartWithContiguousSequence(boolean tool) {
        var protocol = MockerProtocol.OPENAI_RESPONSES;
        var config = new ModelMockerConfig("93002", "fixture", protocol, "fixture", AccessKeyMode.ANY,
                List.of(), List.of(), List.of(), List.of(), StreamPacingMode.FIXED_CHUNKS, 1, 1, "unused", true);
        var tools = tool ? List.of(new ToolCallSpec("call_test", "contract_lookup", JSONObject.of("nonce", "test"), null))
                : List.<ToolCallSpec>of();
        var plan = new MockCompletionPlan("test", 100L, config, JSONObject.of("parallel_tool_calls", false),
                new MockerSample("fixture", protocol.name(), List.of("synthetic"), tools), "synthetic", new TokenUsage(1, 0, 1),
                0, 0, false, false, 1, true, tool);
        var frames = new OpenAiResponsesRenderer().stream(plan);
        var events = frames.stream().map(f -> JSON.parseObject(f.data())).toList();
        assertThat(events.stream().map(e -> e.getInteger("sequence_number")))
                .containsExactlyElementsOf(IntStream.range(0, events.size()).boxed().toList());
        assertThat(frames.stream().map(SseFrame::eventName)).startsWith("response.created", "response.in_progress")
                .endsWith("response.output_text.done", "response.content_part.done", "response.output_item.done", "response.completed");
        var completed = events.getLast().getJSONObject("response");
        assertThat(completed.getBoolean("parallel_tool_calls")).isFalse();
        var output = completed.getJSONArray("output");
        var done = events.stream().filter(e -> "response.output_item.done".equals(e.getString("type"))).toList();
        assertThat(done).hasSize(tool ? 2 : 1);
        for (int i = 0; i < done.size(); i++) {
            assertThat(done.get(i).getInteger("output_index")).isEqualTo(i);
            assertThat(done.get(i).getJSONObject("item")).isEqualTo(output.getJSONObject(i));
        }
        if (tool) {
            assertThat(frames.stream().map(SseFrame::eventName)).containsSubsequence(
                    "response.function_call_arguments.delta", "response.function_call_arguments.done", "response.output_item.done");
        }
    }
}

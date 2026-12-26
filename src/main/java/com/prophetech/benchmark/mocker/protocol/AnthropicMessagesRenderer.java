package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;

@Component
public class AnthropicMessagesRenderer implements MockProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.ANTHROPIC_MESSAGES;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        JSONArray content = new JSONArray();
        content.add(JSONObject.of("type", "text", "text", plan.outputText()));
        if (plan.includeToolCalls()) {
            content.addAll(ProtocolJson.anthropicToolUseBlocks(plan.sample().safeToolCalls()));
        }

        JSONObject root = new JSONObject();
        root.put("id", "msg_" + plan.id());
        root.put("type", "message");
        root.put("role", "assistant");
        root.put("model", plan.config().model());
        root.put("content", content);
        root.put("stop_reason", stopReason(plan));
        root.put("stop_sequence", null);
        root.put("usage", ProtocolJson.anthropicUsage(plan.usage()));
        return root;
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        frames.add(event("message_start", JSONObject.of(
                "type", "message_start",
                "message", messageStart(plan)
        ), false));
        frames.add(event("content_block_start", JSONObject.of(
                "type", "content_block_start",
                "index", 0,
                "content_block", JSONObject.of("type", "text", "text", "")
        ), false));
        for (String chunk : ProtocolJson.textChunks(plan.outputText(), plan.contentChunkCount())) {
            frames.add(event("content_block_delta", JSONObject.of(
                    "type", "content_block_delta",
                    "index", 0,
                    "delta", JSONObject.of("type", "text_delta", "text", chunk)
            ), true));
        }
        frames.add(event("content_block_stop", JSONObject.of("type", "content_block_stop", "index", 0), false));
        if (plan.includeToolCalls()) {
            frames.addAll(toolUseFrames(plan, 1));
        }
        frames.add(event("message_delta", JSONObject.of(
                "type", "message_delta",
                "delta", JSONObject.of("stop_reason", stopReason(plan), "stop_sequence", null),
                "usage", JSONObject.of("output_tokens", plan.usage().outputTokens())
        ), false));
        frames.add(event("message_stop", JSONObject.of("type", "message_stop"), false));
        return frames;
    }

    private String stopReason(MockCompletionPlan plan) {
        return plan.toolFixture() && plan.includeToolCalls() ? "tool_use" : "end_turn";
    }

    @Override
    public JSONObject error(String message) {
        return JSONObject.of(
                "type", "error",
                "error", JSONObject.of(
                        "type", "model_mocker_error",
                        "message", message
                )
        );
    }

    private SseFrame event(String eventName, JSONObject data, boolean contentFrame) {
        return SseFrame.named(eventName, JSON.toJSONString(data), contentFrame);
    }

    private JSONObject messageStart(MockCompletionPlan plan) {
        JSONObject message = new JSONObject();
        message.put("id", "msg_" + plan.id());
        message.put("type", "message");
        message.put("role", "assistant");
        message.put("model", plan.config().model());
        message.put("content", new JSONArray());
        message.put("stop_reason", null);
        message.put("stop_sequence", null);
        message.put("usage", JSONObject.of(
                "input_tokens", plan.usage().uncachedInputTokens(),
                "cache_creation_input_tokens", plan.usage().cacheCreationTokens(),
                "cache_read_input_tokens", plan.usage().cacheTokens(),
                "output_tokens", 1
        ));
        return message;
    }

    private List<SseFrame> toolUseFrames(MockCompletionPlan plan, int startIndex) {
        List<SseFrame> frames = new ArrayList<>();
        int index = startIndex;
        for (ToolCallSpec call : plan.sample().safeToolCalls()) {
            frames.add(event("content_block_start", JSONObject.of(
                    "type", "content_block_start",
                    "index", index,
                    "content_block", JSONObject.of("type", "tool_use", "id", call.id(), "name", call.name(), "input", new JSONObject())
            ), false));
            String arguments = call.arguments() == null ? "{}" : call.arguments().toJSONString();
            frames.add(event("content_block_delta", JSONObject.of(
                    "type", "content_block_delta",
                    "index", index,
                    "delta", JSONObject.of("type", "input_json_delta", "partial_json", arguments)
            ), true));
            frames.add(event("content_block_stop", JSONObject.of("type", "content_block_stop", "index", index), false));
            index += 1;
        }
        return frames;
    }
}

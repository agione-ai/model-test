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
public class OpenAiResponsesRenderer implements MockProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.OPENAI_RESPONSES;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        JSONObject root = responseShell(plan, "completed");
        JSONArray output = new JSONArray();
        if (plan.includeToolCalls()) {
            output.addAll(functionCallItems(plan));
        }
        output.add(messageItem(plan, "completed", true));
        root.put("output", output);
        root.put("usage", ProtocolJson.responseUsage(plan.usage()));
        return root;
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        if (plan.toolFixture()) {
            return ResponsesFixtureStream.render(plan, responseShell(plan, "in_progress"), nonStream(plan));
        }
        List<SseFrame> frames = new ArrayList<>();
        frames.add(event("response.created", JSONObject.of("type", "response.created", "response", responseShell(plan, "in_progress")), false));
        if (plan.includeToolCalls()) {
            frames.addAll(functionCallFrames(plan));
        }
        int textIndex = 0;
        JSONObject item = messageItem(plan, "in_progress", false);
        frames.add(event("response.output_item.added", JSONObject.of("type", "response.output_item.added", "output_index", textIndex, "item", item), false));
        frames.add(event("response.content_part.added", JSONObject.of(
                "type", "response.content_part.added",
                "item_id", item.getString("id"),
                "output_index", textIndex,
                "content_index", 0,
                "part", JSONObject.of("type", "output_text", "text", "")
        ), false));
        for (String chunk : ProtocolJson.textChunks(plan.outputText(), plan.contentChunkCount())) {
            frames.add(event("response.output_text.delta", JSONObject.of(
                    "type", "response.output_text.delta",
                    "item_id", item.getString("id"),
                    "output_index", textIndex,
                    "content_index", 0,
                    "delta", chunk
            ), true));
        }
        frames.add(event("response.output_text.done", JSONObject.of(
                "type", "response.output_text.done",
                "item_id", item.getString("id"),
                "output_index", textIndex,
                "content_index", 0,
                "text", plan.outputText()
        ), false));
        frames.add(event("response.completed", JSONObject.of("type", "response.completed", "response", nonStream(plan)), false));
        return frames;
    }

    @Override
    public JSONObject error(String message) {
        return JSONObject.of(
                "error", JSONObject.of(
                        "message", message,
                        "type", "server_error",
                        "code", "model_mocker_error"
                )
        );
    }

    private SseFrame event(String eventName, JSONObject data, boolean contentFrame) {
        return SseFrame.named(eventName, JSON.toJSONString(data), contentFrame);
    }

    private JSONObject responseShell(MockCompletionPlan plan, String status) {
        JSONObject root = new JSONObject();
        root.put("id", "resp_" + plan.id());
        root.put("object", "response");
        root.put("created_at", plan.createdEpochSeconds());
        root.put("status", status);
        root.put("model", plan.config().model());
        root.put("parallel_tool_calls", !plan.toolFixture() || !Boolean.FALSE.equals(plan.requestBody().get("parallel_tool_calls")));
        root.put("temperature", plan.requestBody().getDouble("temperature"));
        root.put("top_p", plan.requestBody().getDouble("top_p"));
        return root;
    }

    private JSONObject messageItem(MockCompletionPlan plan, String status, boolean includeText) {
        JSONObject text = new JSONObject();
        text.put("type", "output_text");
        text.put("text", includeText ? plan.outputText() : "");
        text.put("annotations", new JSONArray());

        JSONObject item = new JSONObject();
        item.put("id", "msg_" + plan.id());
        item.put("type", "message");
        item.put("status", status);
        item.put("role", "assistant");
        item.put("content", JSONArray.of(text));
        return item;
    }

    private JSONArray functionCallItems(MockCompletionPlan plan) {
        JSONArray items = new JSONArray();
        for (ToolCallSpec call : plan.sample().safeToolCalls()) {
            JSONObject item = new JSONObject();
            item.put("id", "fc_" + call.id());
            item.put("type", "function_call");
            item.put("status", "completed");
            item.put("call_id", call.id());
            item.put("name", call.name());
            item.put("arguments", call.arguments() == null ? "{}" : call.arguments().toJSONString());
            items.add(item);
        }
        return items;
    }

    private List<SseFrame> functionCallFrames(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        int outputIndex = 0;
        for (ToolCallSpec call : plan.sample().safeToolCalls()) {
            JSONObject item = JSONObject.of(
                    "id", "fc_" + call.id(),
                    "type", "function_call",
                    "status", "in_progress",
                    "call_id", call.id(),
                    "name", call.name(),
                    "arguments", ""
            );
            frames.add(event("response.output_item.added", JSONObject.of("type", "response.output_item.added", "output_index", outputIndex, "item", item), false));
            String arguments = call.arguments() == null ? "{}" : call.arguments().toJSONString();
            frames.add(event("response.function_call_arguments.delta", JSONObject.of(
                    "type", "response.function_call_arguments.delta",
                    "item_id", item.getString("id"),
                    "output_index", outputIndex,
                    "delta", arguments
            ), true));
            frames.add(event("response.function_call_arguments.done", JSONObject.of(
                    "type", "response.function_call_arguments.done",
                    "item_id", item.getString("id"),
                    "output_index", outputIndex,
                    "arguments", arguments
            ), false));
            outputIndex += 1;
        }
        return frames;
    }
}

package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;

@Component
public class OpenAiChatRenderer implements MockProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.OPENAI_CHAT_COMPLETIONS;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        JSONObject message = new JSONObject();
        message.put("role", "assistant");
        message.put("content", plan.outputText());
        if (plan.includeToolCalls()) {
            message.put("tool_calls", ProtocolJson.openAiToolCalls(plan.sample().safeToolCalls()));
        }

        JSONObject choice = new JSONObject();
        choice.put("index", 0);
        choice.put("message", message);
        choice.put("finish_reason", finishReason(plan));

        JSONObject root = new JSONObject();
        root.put("id", "chatcmpl-" + plan.id());
        root.put("object", "chat.completion");
        root.put("created", plan.createdEpochSeconds());
        root.put("model", plan.config().model());
        root.put("choices", JSONArray.of(choice));
        root.put("usage", ProtocolJson.openAiUsage(plan.usage()));
        return root;
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        frames.add(SseFrame.unnamed(JSON.toJSONString(chunk(plan, JSONObject.of("role", "assistant"), null, null)), false));
        if (plan.includeToolCalls()) {
            frames.addAll(toolCallFrames(plan));
        }
        for (String chunk : ProtocolJson.textChunks(plan.outputText(), plan.contentChunkCount())) {
            frames.add(SseFrame.unnamed(JSON.toJSONString(chunk(plan, JSONObject.of("content", chunk), null, null)), true));
        }
        frames.add(SseFrame.unnamed(JSON.toJSONString(chunk(plan, new JSONObject(), finishReason(plan), ProtocolJson.openAiUsage(plan.usage()))), false));
        frames.add(SseFrame.unnamed("[DONE]", false));
        return frames;
    }

    private String finishReason(MockCompletionPlan plan) {
        return plan.toolFixture() && plan.includeToolCalls() ? "tool_calls" : "stop";
    }

    @Override
    public JSONObject error(String message) {
        return JSONObject.of(
                "error", JSONObject.of(
                        "message", message,
                        "type", "server_error",
                        "param", null,
                        "code", "model_mocker_error"
                )
        );
    }

    private JSONObject chunk(MockCompletionPlan plan, JSONObject delta, String finishReason, JSONObject usage) {
        JSONObject choice = new JSONObject();
        choice.put("index", 0);
        choice.put("delta", delta);
        choice.put("finish_reason", finishReason);

        JSONObject root = new JSONObject();
        root.put("id", "chatcmpl-" + plan.id());
        root.put("object", "chat.completion.chunk");
        root.put("created", plan.createdEpochSeconds());
        root.put("model", plan.config().model());
        root.put("choices", JSONArray.of(choice));
        if (usage != null) {
            root.put("usage", usage);
        }
        return root;
    }

    private List<SseFrame> toolCallFrames(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        JSONArray calls = ProtocolJson.openAiToolCalls(plan.sample().safeToolCalls());
        for (int i = 0; i < calls.size(); i += 1) {
            JSONObject call = calls.getJSONObject(i);
            JSONObject function = call.getJSONObject("function");
            JSONObject functionDelta = new JSONObject();
            functionDelta.put("name", function.getString("name"));
            functionDelta.put("arguments", function.getString("arguments"));
            JSONObject deltaCall = new JSONObject();
            deltaCall.put("index", i);
            deltaCall.put("id", call.getString("id"));
            deltaCall.put("type", "function");
            deltaCall.put("function", functionDelta);
            frames.add(SseFrame.unnamed(JSON.toJSONString(chunk(plan, JSONObject.of("tool_calls", JSONArray.of(deltaCall)), null, null)), true));
        }
        return frames;
    }
}

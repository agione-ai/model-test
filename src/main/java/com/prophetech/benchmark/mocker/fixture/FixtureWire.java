package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.protocol.SseFrame;

import java.util.ArrayList;
import java.util.List;

/** 专用夹具的确定性响应形态；标记为合成数据，不含模型隐私内容或真实签名。 */
public record FixtureWire(JSONObject body, List<SseFrame> events) {
    public static FixtureWire reasoning(MockerProtocol protocol, String nonce, String model) {
        String opaque = ReasoningFixture.opaque(nonce);
        String call = ReasoningFixture.callId(nonce);
        String sample = "synthetic-summary";
        var frames = new ArrayList<SseFrame>();
        if (protocol == MockerProtocol.OPENAI_CHAT_COMPLETIONS) {
            var usage = JSONObject.of("prompt_tokens", 17, "completion_tokens", 7, "total_tokens", 24,
                    "completion_tokens_details", JSONObject.of("reasoning_tokens", 3));
            var body = chat(nonce, model, JSONObject.of("role", "assistant", "content", sample), "stop", false);
            body.put("usage", usage);
            event(frames, null, chat(nonce, model, JSONObject.of("role", "assistant", "content", sample), "stop", true));
            event(frames, null, JSONObject.of("id", "chatcmpl-fixture-" + nonce, "object", "chat.completion.chunk", "model", model,
                    "created", 1, "choices", new JSONArray(), "usage", usage));
            frames.add(SseFrame.unnamed("[DONE]", false));
            return new FixtureWire(body, frames);
        }
        if (protocol == MockerProtocol.ANTHROPIC_MESSAGES) {
            var thinking = JSONObject.of("type", "thinking", "thinking", sample, "signature", opaque);
            var tool = JSONObject.of("type", "tool_use", "id", call, "name", "scene3_reason", "input", JSONObject.of("key", "safe"));
            var body = message(nonce, model, JSONArray.of(thinking, tool), "tool_use");
            event(frames, "message_start", JSONObject.of("message", message(nonce, model, new JSONArray(), null)));
            event(frames, "content_block_start", JSONObject.of("index", 0, "content_block", JSONObject.of("type", "thinking", "thinking", "")));
            delta(frames, 0, "thinking_delta", "thinking", sample);
            delta(frames, 0, "signature_delta", "signature", opaque);
            event(frames, "content_block_stop", JSONObject.of("index", 0));
            event(frames, "content_block_start", JSONObject.of("index", 1, "content_block",
                    JSONObject.of("type", "tool_use", "id", call, "name", "scene3_reason", "input", new JSONObject())));
            delta(frames, 1, "input_json_delta", "partial_json", "{\"key\":\"safe\"}");
            event(frames, "content_block_stop", JSONObject.of("index", 1));
            stopMessage(frames, "tool_use");
            return new FixtureWire(body, frames);
        }
        String ri = "rs_fixture_" + nonce;
        var summary = JSONObject.of("type", "summary_text", "text", sample);
        var reasoning = JSONObject.of("id", ri, "type", "reasoning", "summary", JSONArray.of(summary), "encrypted_content", opaque);
        var function = JSONObject.of("id", "fc_fixture_" + nonce, "type", "function_call", "call_id", call,
                "name", "scene3_reason", "arguments", "{\"key\":\"safe\"}", "status", "completed");
        var body = responses(nonce, model, JSONArray.of(reasoning, function), "completed");
        responseEvent(frames, "response.created", JSONObject.of("response", responses(nonce, model, new JSONArray(), "in_progress")));
        responseEvent(frames, "response.output_item.added", JSONObject.of("output_index", 0, "item", JSONObject.of("id", ri, "type", "reasoning", "summary", new JSONArray())));
        responseEvent(frames, "response.reasoning_summary_text.delta", JSONObject.of("output_index", 0, "summary_index", 0, "item_id", ri, "delta", sample));
        responseEvent(frames, "response.reasoning_summary_text.done", JSONObject.of("output_index", 0, "summary_index", 0, "item_id", ri, "text", sample));
        responseEvent(frames, "response.output_item.done", JSONObject.of("output_index", 0, "item", reasoning));
        var partial = JSONObject.of(); partial.putAll(function); partial.put("arguments", ""); partial.put("status", "in_progress");
        responseEvent(frames, "response.output_item.added", JSONObject.of("output_index", 1, "item", partial));
        responseEvent(frames, "response.function_call_arguments.delta", JSONObject.of("output_index", 1, "item_id", function.get("id"), "delta", function.get("arguments")));
        responseEvent(frames, "response.function_call_arguments.done", JSONObject.of("output_index", 1, "item_id", function.get("id"), "arguments", function.get("arguments")));
        responseEvent(frames, "response.output_item.done", JSONObject.of("output_index", 1, "item", function));
        responseEvent(frames, "response.completed", JSONObject.of("response", body));
        return new FixtureWire(body, frames);
    }

    public static FixtureWire terminal(MockerProtocol protocol, String nonce, String model, boolean cut) {
        String text = cut ? "{\"result\":{" : "synthetic-refusal";
        var frames = new ArrayList<SseFrame>();
        if (protocol == MockerProtocol.OPENAI_CHAT_COMPLETIONS) {
            String kind = cut ? "content" : "refusal";
            String finish = cut ? "length" : "stop";
            var body = chat(nonce, model, JSONObject.of("role", "assistant", kind, text), finish, false);
            // 网关需要合法 usage 结算，避免把夹具缺用量误报成截断/拒答改写。
            var usage = JSONObject.of("prompt_tokens", 17, "completion_tokens", 7, "total_tokens", 24);
            body.put("usage", usage);
            event(frames, null, chat(nonce, model, JSONObject.of("role", "assistant", kind, text), null, true));
            event(frames, null, chat(nonce, model, new JSONObject(), finish, true));
            event(frames, null, JSONObject.of("id", "chatcmpl-fixture-" + nonce, "object", "chat.completion.chunk",
                    "created", 1, "model", model, "choices", new JSONArray(), "usage", usage));
            frames.add(SseFrame.unnamed("[DONE]", false));
            return new FixtureWire(body, frames);
        }
        if (protocol == MockerProtocol.ANTHROPIC_MESSAGES) {
            String finish = cut ? "max_tokens" : "refusal";
            var body = message(nonce, model, JSONArray.of(JSONObject.of("type", "text", "text", text)), finish);
            event(frames, "message_start", JSONObject.of("message", message(nonce, model, new JSONArray(), null)));
            event(frames, "content_block_start", JSONObject.of("index", 0, "content_block", JSONObject.of("type", "text", "text", "")));
            delta(frames, 0, "text_delta", "text", text);
            event(frames, "content_block_stop", JSONObject.of("index", 0));
            stopMessage(frames, finish);
            return new FixtureWire(body, frames);
        }
        String status = cut ? "incomplete" : "completed";
        String id = "msg_fixture_" + nonce;
        var part = cut ? JSONObject.of("type", "output_text", "text", text, "annotations", new JSONArray())
                : JSONObject.of("type", "refusal", "refusal", text);
        var item = JSONObject.of("type", "message", "id", id, "role", "assistant", "status", status, "content", JSONArray.of(part));
        var body = responses(nonce, model, JSONArray.of(item), status);
        if (cut) body.put("incomplete_details", JSONObject.of("reason", "max_output_tokens"));
        responseEvent(frames, "response.created", JSONObject.of("response", responses(nonce, model, new JSONArray(), "in_progress")));
        responseEvent(frames, "response.output_item.added", JSONObject.of("output_index", 0, "item",
                JSONObject.of("type", "message", "id", id, "role", "assistant", "status", "in_progress", "content", new JSONArray())));
        responseEvent(frames, "response.content_part.added", JSONObject.of("output_index", 0, "content_index", 0, "item_id", id,
                "part", cut ? JSONObject.of("type", "output_text", "text", "", "annotations", new JSONArray())
                        : JSONObject.of("type", "refusal", "refusal", "")));
        responseEvent(frames, cut ? "response.output_text.delta" : "response.refusal.delta",
                JSONObject.of("output_index", 0, "content_index", 0, "item_id", id, "delta", text));
        responseEvent(frames, cut ? "response.output_text.done" : "response.refusal.done",
                JSONObject.of("output_index", 0, "content_index", 0, "item_id", id, cut ? "text" : "refusal", text));
        responseEvent(frames, "response.content_part.done", JSONObject.of("output_index", 0, "content_index", 0, "item_id", id, "part", part));
        responseEvent(frames, "response.output_item.done", JSONObject.of("output_index", 0, "item", item));
        responseEvent(frames, "response." + status, JSONObject.of("response", body));
        return new FixtureWire(body, frames);
    }

    private static JSONObject chat(String nonce, String model, JSONObject part, String finish, boolean stream) {
        return JSONObject.of("id", "chatcmpl-fixture-" + nonce, "object", stream ? "chat.completion.chunk" : "chat.completion",
                "created", 1, "model", model, "choices", JSONArray.of(JSONObject.of("index", 0, "finish_reason", finish,
                        stream ? "delta" : "message", part)));
    }

    private static JSONObject message(String nonce, String model, JSONArray content, String stop) {
        return JSONObject.of("type", "message", "id", "msg_fixture_" + nonce, "role", "assistant", "model", model,
                "content", content, "stop_reason", stop, "usage", JSONObject.of("input_tokens", 4, "output_tokens", 7));
    }

    private static JSONObject responses(String nonce, String model, JSONArray output, String status) {
        return JSONObject.of("id", "resp_fixture_" + nonce, "object", "response", "status", status, "created_at", 1,
                "model", model, "output", output, "usage", JSONObject.of("input_tokens", 4, "output_tokens", 7, "total_tokens", 11));
    }

    private static void delta(List<SseFrame> frames, int i, String type, String field, String text) {
        event(frames, "content_block_delta", JSONObject.of("index", i, "delta", JSONObject.of("type", type, field, text)));
    }

    private static void stopMessage(List<SseFrame> frames, String stop) {
        event(frames, "message_delta", JSONObject.of("delta", JSONObject.of("stop_reason", stop), "usage", JSONObject.of("output_tokens", 7)));
        event(frames, "message_stop", new JSONObject());
    }

    private static void responseEvent(List<SseFrame> frames, String type, JSONObject content) {
        content.put("sequence_number", frames.size());
        event(frames, type, content);
    }

    private static void event(List<SseFrame> frames, String type, JSONObject content) {
        if (type != null) content.put("type", type);
        frames.add(type == null ? SseFrame.unnamed(content.toJSONString(), false) : SseFrame.named(type, content.toJSONString(), false));
    }
}

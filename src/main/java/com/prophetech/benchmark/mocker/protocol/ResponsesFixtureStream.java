package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;

import java.util.ArrayList;
import java.util.List;

/** 专用 Responses 夹具的事件生命周期；不改变原有压测夹具的帧数。 */
final class ResponsesFixtureStream {
    private final List<SseFrame> frames = new ArrayList<>();

    static List<SseFrame> render(MockCompletionPlan plan, JSONObject running, JSONObject completed) {
        var stream = new ResponsesFixtureStream();
        running.put("output", new JSONArray());
        stream.add("response.created", JSONObject.of("response", running), false);
        stream.add("response.in_progress", JSONObject.of("response", running), false);
        var output = completed.getJSONArray("output");
        // 用同一份最终输出生成各 done 事件，防止流式 ID、索引或内容与最终快照不一致。
        for (int index = 0; index < output.size(); index++) {
            JSONObject item = output.getJSONObject(index);
            if ("function_call".equals(item.getString("type"))) stream.function(index, item);
            else stream.message(index, item, plan.contentChunkCount());
        }
        stream.add("response.completed", JSONObject.of("response", completed), false);
        return List.copyOf(stream.frames);
    }

    private void function(int index, JSONObject item) {
        String id = item.getString("id");
        String arguments = item.getString("arguments");
        JSONObject pending = new JSONObject(item);
        pending.put("status", "in_progress");
        pending.put("arguments", "");
        add("response.output_item.added", JSONObject.of("output_index", index, "item", pending), false);
        add("response.function_call_arguments.delta", JSONObject.of("output_index", index, "item_id", id, "delta", arguments), true);
        add("response.function_call_arguments.done", JSONObject.of("output_index", index, "item_id", id, "arguments", arguments), false);
        add("response.output_item.done", JSONObject.of("output_index", index, "item", item), false);
    }

    private void message(int index, JSONObject item, int chunks) {
        String id = item.getString("id");
        JSONObject pending = new JSONObject(item);
        pending.put("status", "in_progress");
        pending.put("content", new JSONArray());
        add("response.output_item.added", JSONObject.of("output_index", index, "item", pending), false);
        JSONObject part = new JSONObject(item.getJSONArray("content").getJSONObject(0));
        part.put("logprobs", new JSONArray());
        item.getJSONArray("content").set(0, part);
        JSONObject startPart = new JSONObject(part);
        startPart.put("text", "");
        add("response.content_part.added", content(index, id, "part", startPart), false);
        String text = part.getString("text");
        for (String chunk : ProtocolJson.textChunks(text, chunks)) {
            JSONObject delta = content(index, id, "delta", chunk);
            delta.put("logprobs", new JSONArray());
            add("response.output_text.delta", delta, true);
        }
        JSONObject textDone = content(index, id, "text", text);
        textDone.put("logprobs", new JSONArray());
        add("response.output_text.done", textDone, false);
        add("response.content_part.done", content(index, id, "part", part), false);
        add("response.output_item.done", JSONObject.of("output_index", index, "item", item), false);
    }

    private JSONObject content(int index, String itemId, String field, Object value) {
        return JSONObject.of("output_index", index, "item_id", itemId, "content_index", 0, field, value);
    }

    private void add(String event, JSONObject data, boolean contentFrame) {
        data.put("type", event);
        data.put("sequence_number", frames.size());
        frames.add(SseFrame.named(event, data.toJSONString(), contentFrame));
    }
}

package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;

import java.util.ArrayList;
import java.util.List;

final class ProtocolJson {
    private ProtocolJson() {
    }

    static JSONObject openAiUsage(TokenUsage usage) {
        JSONObject promptDetails = new JSONObject();
        promptDetails.put("cached_tokens", usage.cacheTokens());
        JSONObject completionDetails = new JSONObject();
        completionDetails.put("reasoning_tokens", Math.max(0, usage.outputTokens() / 20));
        completionDetails.put("accepted_prediction_tokens", 0);
        completionDetails.put("rejected_prediction_tokens", 0);

        JSONObject root = new JSONObject();
        root.put("prompt_tokens", usage.inputTokens());
        root.put("completion_tokens", usage.outputTokens());
        root.put("total_tokens", usage.totalTokens());
        root.put("prompt_tokens_details", promptDetails);
        root.put("completion_tokens_details", completionDetails);
        return root;
    }

    static JSONObject responseUsage(TokenUsage usage) {
        JSONObject inputDetails = new JSONObject();
        inputDetails.put("cached_tokens", usage.cacheTokens());
        JSONObject outputDetails = new JSONObject();
        outputDetails.put("reasoning_tokens", Math.max(0, usage.outputTokens() / 20));

        JSONObject root = new JSONObject();
        root.put("input_tokens", usage.inputTokens());
        root.put("input_tokens_details", inputDetails);
        root.put("output_tokens", usage.outputTokens());
        root.put("output_tokens_details", outputDetails);
        root.put("total_tokens", usage.totalTokens());
        return root;
    }

    static JSONObject anthropicUsage(TokenUsage usage) {
        JSONObject root = new JSONObject();
        root.put("input_tokens", usage.uncachedInputTokens());
        root.put("cache_creation_input_tokens", usage.cacheCreationTokens());
        root.put("cache_read_input_tokens", usage.cacheTokens());
        root.put("output_tokens", usage.outputTokens());
        return root;
    }

    static JSONArray openAiToolCalls(List<ToolCallSpec> toolCalls) {
        JSONArray array = new JSONArray();
        for (int i = 0; i < toolCalls.size(); i += 1) {
            ToolCallSpec call = toolCalls.get(i);
            JSONObject function = new JSONObject();
            function.put("name", call.name());
            function.put("arguments", call.arguments() == null ? "{}" : call.arguments().toJSONString());
            JSONObject item = new JSONObject();
            item.put("id", call.id());
            item.put("type", "function");
            item.put("function", function);
            array.add(item);
        }
        return array;
    }

    static JSONArray anthropicToolUseBlocks(List<ToolCallSpec> toolCalls) {
        JSONArray array = new JSONArray();
        for (ToolCallSpec call : toolCalls) {
            JSONObject item = new JSONObject();
            item.put("type", "tool_use");
            item.put("id", call.id());
            item.put("name", call.name());
            item.put("input", call.arguments() == null ? new JSONObject() : call.arguments());
            array.add(item);
        }
        return array;
    }

    static List<String> textChunks(String outputText, int contentChunkCount) {
        int targetFrames = Math.max(1, contentChunkCount);
        int chunkSize = Math.max(1, (int) Math.ceil((double) outputText.length() / targetFrames));
        List<String> chunks = new ArrayList<>();
        for (int start = 0; start < outputText.length(); start += chunkSize) {
            chunks.add(outputText.substring(start, Math.min(outputText.length(), start + chunkSize)));
        }
        return chunks;
    }
}

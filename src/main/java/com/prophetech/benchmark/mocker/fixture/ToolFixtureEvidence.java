package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.alibaba.fastjson2.JSONWriter;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Set;
import java.util.regex.Pattern;

/** 只记录固定字段与可辨识的合成值；非夹具流量、认证头和任意文本不会写入证据。 */
public final class ToolFixtureEvidence {
    private static final Logger LOG = LoggerFactory.getLogger(ToolFixtureEvidence.class);
    private static final Set<String> FIELDS = Set.of("model", "stream", "max_tokens", "max_completion_tokens", "max_output_tokens",
            "temperature", "parallel_tool_calls", "store", "messages", "input", "tools", "tool_choice", "role", "content",
            "type", "function", "name", "parameters", "input_schema", "properties", "nonce", "required", "additionalProperties",
            "strict", "id", "tool_call_id", "tool_calls", "arguments", "call_id", "output", "tool_use_id", "is_error",
            "disable_parallel_tool_use", "status", "text");
    private static final Set<String> VALUES = Set.of("user", "assistant", "tool", "function", "tool_use", "tool_result",
            "function_call", "function_call_output", "message", "input_text", "output_text", "object", "string", "nonce",
            "completed", "contract_lookup", "2023-06-01", "2026-10-21", "");
    private static final Set<String> TOOL_CHOICE_MODES = Set.of("auto", "none", "required", "any");
    private static final Pattern SYNTHETIC = Pattern.compile("(?:[a-f0-9]{32}|(?:tool-fixture(?:-typed|-parameter)?:|fixture-call:|fixture-result:|call_fixture_|call_wrong_|fc_call_fixture_)[a-f0-9]{32}|(?:gw-)?tool-contract(?:-v[0-9]+)?-(?:chat|responses|messages))");

    private ToolFixtureEvidence() {}

    public static void record(String code, String version, JSONObject body, ToolFixtureContract.Decision decision) {
        if (decision.nonce() == null) return;
        JSONObject trace = JSONObject.of("mockerCode", code, "nonce", decision.nonce(), "stage", decision.stage(),
                "outcome", decision.outcome(), "errorProfile", decision.profile().name(), "body", project(body, 0));
        if (version != null) trace.put("anthropicVersion", VALUES.contains(version) ? version : "[redacted]");
        LOG.info("TOOL_FIXTURE_EVIDENCE {}", trace.toJSONString(JSONWriter.Feature.WriteNulls));
    }

    static Object project(Object value, int depth) {
        return project(value, depth, false);
    }

    private static Object project(Object value, int depth, boolean rootToolChoice) {
        if (depth > 10) return "[depth-limit]";
        // 仅放行顶层 tool_choice 字符串或其直属 type 枚举；其他位置继续脱敏。
        if (rootToolChoice && value instanceof String text && TOOL_CHOICE_MODES.contains(text)) return text;
        if (value instanceof JSONObject node) {
            JSONObject result = new JSONObject();
            int omitted = 0;
            for (var e : node.entrySet()) {
                if (!FIELDS.contains(e.getKey())) { omitted++; continue; }
                if (rootToolChoice && "type".equals(e.getKey()) && e.getValue() instanceof String text
                        && TOOL_CHOICE_MODES.contains(text)) {
                    result.put(e.getKey(), text);
                } else if ("arguments".equals(e.getKey()) && e.getValue() instanceof String text && text.length() < 256) {
                    result.put(e.getKey(), safeArguments(text));
                } else {
                    result.put(e.getKey(), project(e.getValue(), depth + 1, depth == 0 && "tool_choice".equals(e.getKey())));
                }
            }
            if (omitted > 0) result.put("_unrecordedKeyCount", omitted);
            return result;
        }
        if (value instanceof JSONArray node) {
            JSONArray result = new JSONArray();
            node.stream().limit(16).forEach(item -> result.add(project(item, depth + 1)));
            if (node.size() > 16) result.add("[array-truncated]");
            return result;
        }
        if (value == null || value instanceof Boolean || value instanceof Number) return value;
        if (value instanceof String text && text.length() <= 120 && (VALUES.contains(text) || SYNTHETIC.matcher(text).matches())) return text;
        return "[redacted]";
    }

    private static String safeArguments(String text) {
        // 只放行固定字段名与合成 nonce；不把任意 JSON 字符串再次写入日志。
        return text.matches("\\{\\s*\"nonce\"\\s*:\\s*\"[a-f0-9]{32}\"\\s*\\}") ? text : "[redacted]";
    }
}

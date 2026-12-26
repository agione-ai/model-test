package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;

import java.util.List;
import java.util.Set;

import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.object;

/** 取证只记录明确枚举与布尔判定；不记录思考内容、签名或不透明载荷。 */
final class ReasoningFixture {
    private static final Set<String> LABELS = Set.of("none", "minimal", "low", "medium", "high", "xhigh", "auto",
            "concise", "detailed", "enabled", "disabled", "adaptive", "bad-effort", "reasoning.encrypted_content");
    private ReasoningFixture() {}

    static ExpandedFixture evaluate(FeatureFixtureRequest req) {
        var body = req.body();
        var observed = new JSONObject();
        collect(observed, body, "reasoning_effort", "reasoning_effort");
        collect(observed, body, "top_p", "top_p");
        var reasoning = object(body.get("reasoning"));
        collect(observed, reasoning, "effort", "reasoning.effort");
        collect(observed, reasoning, "summary", "reasoning.summary");
        var thinking = object(body.get("thinking"));
        collect(observed, thinking, "type", "thinking.type");
        collect(observed, thinking, "budget_tokens", "thinking.budget_tokens");
        collect(observed, object(body.get("output_config")), "effort", "output_config.effort");
        if (body.get("include") instanceof JSONArray a) {
            observed.put("encryptedRequested", a.contains("reasoning.encrypted_content"));
        }
        if (body.get("tools") instanceof JSONArray a) observed.put("toolCount", a.size());
        String path = switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS -> "reasoning_effort";
            case OPENAI_RESPONSES -> "reasoning.effort";
            default -> "output_config.effort";
        };
        String error = null;
        if ("bad-effort".equals(observed.get(path)) || "[other]".equals(observed.get(path))) error = path;
        if ("expand-reason-unsupported".equals(req.scenario()) && observed.containsKey(path)) error = path;
        if ("enabled".equals(observed.get("thinking.type")) && observed.get("thinking.budget_tokens") instanceof Number n
                && n.intValue() < 1) error = "thinking.budget_tokens";
        if ("expand-reason-replay".equals(req.scenario())) {
            boolean opaque = false;
            boolean result = false;
            for (Object item : req.messages()) {
                var o = object(item);
                opaque |= "reasoning".equals(o.get("type")) && opaque(req.nonce()).equals(o.get("encrypted_content"));
                result |= "function_call_output".equals(o.get("type")) && callId(req.nonce()).equals(o.get("call_id"))
                        && "fixture-result".equals(o.get("output"));
                if (o.get("content") instanceof JSONArray blocks) for (Object entry : blocks) {
                    var block = object(entry);
                    opaque |= "thinking".equals(block.get("type")) && opaque(req.nonce()).equals(block.get("signature"));
                    result |= "tool_result".equals(block.get("type")) && callId(req.nonce()).equals(block.get("tool_use_id"))
                            && "fixture-result".equals(block.get("content"));
                }
            }
            observed.put("opaqueRetained", opaque);
            observed.put("toolResultMatched", result);
            if (!(opaque && result)) error = req.protocol().name().equals("OPENAI_RESPONSES") ? "input" : "messages";
        }
        return ExpandedFixture.finish(req, error, observed, null, List.of());
    }

    private static void collect(JSONObject observed, JSONObject input, String key, String path) {
        if (!input.containsKey(key)) return;
        var value = input.get(key);
        observed.put(path, value == null ? "[null]" : value instanceof Number ? value
                : value instanceof String s && LABELS.contains(s) ? s : "[other]");
    }

    static String opaque(String nonce) { return "fixture-opaque-" + nonce; }
    static String callId(String nonce) { return "call_fixture_" + nonce; }
}

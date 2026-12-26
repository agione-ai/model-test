package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockerSample;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;

import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** 专用夹具只接受合成请求。调用 ID 绑定到测试 nonce，无共享会话状态。 */
public final class ToolFixtureContract {
    private static final Map<String, MockerProtocol> CODES = Map.of(
            "93001", MockerProtocol.OPENAI_CHAT_COMPLETIONS,
            "93002", MockerProtocol.OPENAI_RESPONSES,
            "93003", MockerProtocol.ANTHROPIC_MESSAGES);
    private static final Pattern PROMPT = Pattern.compile("tool-fixture(?:(-typed|-parameter))?:([a-f0-9]{32})");
    public static final String TOOL = "contract_lookup";
    public static final int MAX_BODY_BYTES = 16_384;

    private ToolFixtureContract() {}

    public static boolean reserved(String code) { return CODES.containsKey(code); }
    public static boolean matches(String code, MockerProtocol protocol) { return CODES.get(code) == protocol; }

    public static boolean acceptsPath(String code, MockerProtocol protocol, String path) {
        String suffix = switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> "/v1/chat/completions";
            case OPENAI_RESPONSES -> "/v1/responses";
            case ANTHROPIC_MESSAGES -> "/v1/messages";
            default -> "";
        };
        return !suffix.isEmpty() && ("/mocker/" + code + suffix).equals(path);
    }

    public enum ErrorProfile { LEGACY, TYPED, PARAMETER }

    public record Decision(String nonce, String stage, String outcome, ErrorProfile profile, String param) {
        public boolean accepted() { return "accepted".equals(outcome); }
        public boolean callsTool() { return accepted() && "call".equals(stage); }
        public String text() { return (callsTool() ? "fixture-call:" : "fixture-ok:") + nonce; }
        public MockerSample sample() {
            return new MockerSample("tool-contract", "", List.of(text()), callsTool()
                    ? List.of(new ToolCallSpec("call_fixture_" + nonce, TOOL, JSONObject.of("nonce", nonce), null))
                    : List.of());
        }
    }

    public static Decision evaluate(MockerProtocol protocol, JSONObject body) {
        Object input = body.get(protocol == MockerProtocol.OPENAI_RESPONSES ? "input" : "messages");
        JSONArray turns = input instanceof JSONArray arr ? arr : new JSONArray();
        JSONObject first = at(turns, 0);
        String prompt = input instanceof String text ? text : first.getString("content");
        var marker = PROMPT.matcher(prompt == null ? "" : prompt);
        if (!marker.matches() || (!(input instanceof String) && !"user".equals(first.getString("role")))) {
            return new Decision(null, "unknown", "invalid_fixture_marker", ErrorProfile.LEGACY, null);
        }
        String nonce = marker.group(2);
        ErrorProfile profile = switch (marker.group(1) == null ? "" : marker.group(1)) {
            case "-typed" -> ErrorProfile.TYPED;
            case "-parameter" -> ErrorProfile.PARAMETER;
            default -> ErrorProfile.LEGACY;
        };
        if (turns.size() <= 1) {
            return new Decision(nonce, "call", validTool(protocol, body) ? "accepted" : "invalid_tool_selection",
                    profile, "tool_choice");
        }
        JSONObject assistant = at(turns, 1);
        JSONObject result = at(turns, 2);
        String callId = "call_fixture_" + nonce;
        String output = "fixture-result:" + nonce;
        boolean valid = turns.size() == 3 && switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> {
                JSONObject call = only(assistant.get("tool_calls"));
                JSONObject function = obj(call.get("function"));
                yield "assistant".equals(assistant.getString("role")) && typed(call, "function")
                        && callId.equals(call.getString("id")) && validCall(function, nonce, "arguments")
                        && "tool".equals(result.getString("role")) && callId.equals(result.getString("tool_call_id"))
                        && output.equals(result.getString("content"));
            }
            case OPENAI_RESPONSES -> typed(assistant, "function_call") && callId.equals(assistant.getString("call_id"))
                    && validCall(assistant, nonce, "arguments") && typed(result, "function_call_output")
                    && callId.equals(result.getString("call_id")) && output.equals(result.getString("output"));
            case ANTHROPIC_MESSAGES -> {
                JSONObject call = onlyBlock(assistant.get("content"), "tool_use");
                JSONObject toolResult = only(result.get("content"));
                yield "assistant".equals(assistant.getString("role")) && callId.equals(call.getString("id"))
                        && validCall(call, nonce, "input") && "user".equals(result.getString("role"))
                        && typed(toolResult, "tool_result") && callId.equals(toolResult.getString("tool_use_id"))
                        && output.equals(toolResult.getString("content")) && !toolResult.getBooleanValue("is_error");
            }
            default -> false;
        };
        return new Decision(nonce, "result", valid ? "accepted" : "invalid_tool_result", profile,
                valid ? null : resultParameter(protocol, turns, result, callId, output));
    }

    private static String resultParameter(MockerProtocol protocol, JSONArray turns, JSONObject result, String id, String output) {
        // 仅对存在的回填对象报告精确字段；无法归因于 ID 或值时使用容器字段。
        String container = protocol == MockerProtocol.OPENAI_RESPONSES ? "input" : "messages";
        if (turns.size() != 3) return container;
        return switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> !"tool".equals(result.getString("role")) ? container
                    : !id.equals(result.getString("tool_call_id")) ? "messages[2].tool_call_id"
                    : !output.equals(result.getString("content")) ? "messages[2].content" : container;
            case OPENAI_RESPONSES -> !typed(result, "function_call_output") ? container
                    : !id.equals(result.getString("call_id")) ? "input[2].call_id"
                    : !output.equals(result.getString("output")) ? "input[2].output" : container;
            case ANTHROPIC_MESSAGES -> {
                JSONObject block = only(result.get("content"));
                if (!typed(block, "tool_result")) yield container;
                if (!id.equals(block.getString("tool_use_id"))) yield "messages[2].content[0].tool_use_id";
                if (!output.equals(block.getString("content"))) yield "messages[2].content[0].content";
                yield container;
            }
            default -> container;
        };
    }

    private static boolean validTool(MockerProtocol protocol, JSONObject body) {
        JSONObject tool = only(body.get("tools"));
        JSONObject choice = obj(body.get("tool_choice"));
        return switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> typed(tool, "function") && typed(choice, "function")
                    && named(obj(tool.get("function"))) && named(obj(choice.get("function")));
            case OPENAI_RESPONSES -> typed(tool, "function") && typed(choice, "function") && named(tool) && named(choice);
            case ANTHROPIC_MESSAGES -> named(tool) && typed(choice, "tool") && named(choice);
            default -> false;
        };
    }

    private static boolean validCall(JSONObject call, String nonce, String argumentField) {
        if (!named(call)) return false;
        Object arg = call.get(argumentField);
        try {
            JSONObject data = arg instanceof String text ? JSON.parseObject(text) : obj(arg);
            return data != null && data.size() == 1 && nonce.equals(data.getString("nonce"));
        } catch (RuntimeException e) {
            return false;
        }
    }

    private static boolean named(JSONObject o) { return TOOL.equals(o.getString("name")); }
    private static boolean typed(JSONObject o, String type) { return type.equals(o.getString("type")); }
    private static JSONObject at(JSONArray a, int i) { return i < a.size() ? obj(a.get(i)) : new JSONObject(); }
    private static JSONObject obj(Object o) { return o instanceof JSONObject value ? value : new JSONObject(); }
    private static JSONObject only(Object o) { return o instanceof JSONArray a && a.size() == 1 ? at(a, 0) : new JSONObject(); }
    private static JSONObject onlyBlock(Object o, String type) {
        if (!(o instanceof JSONArray a)) return new JSONObject();
        List<JSONObject> blocks = a.stream().map(ToolFixtureContract::obj).filter(x -> typed(x, type)).toList();
        return blocks.size() == 1 ? blocks.getFirst() : new JSONObject();
    }
}

package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import java.util.List;


import static org.assertj.core.api.Assertions.assertThat;

class ToolFixtureContractTest {
    private static final String NONCE = "1234567890abcdef1234567890abcdef";
    private static final String PROMPT = "tool-fixture:" + NONCE;
    private static final String ID = "call_fixture_" + NONCE;
    private static final String WRONG_ID = "call_wrong_" + NONCE;
    private static final String RESULT = "fixture-result:" + NONCE;
    private static final String TOOL = ToolFixtureContract.TOOL;

    @ParameterizedTest
    @EnumSource(value = MockerProtocol.class, names = {"OPENAI_CHAT_COMPLETIONS", "OPENAI_RESPONSES", "ANTHROPIC_MESSAGES"})
    void requiresMatchingCallAndResult(MockerProtocol protocol) {
        var call = ToolFixtureContract.evaluate(protocol, initial(protocol));
        assertThat(call.callsTool()).isTrue();
        assertThat(call.sample().safeToolCalls()).singleElement().satisfies(item -> {
            assertThat(item.id()).isEqualTo(ID);
            assertThat(item.arguments().getString("nonce")).isEqualTo(NONCE);
        });
        var result = ToolFixtureContract.evaluate(protocol, followup(protocol, ID, RESULT));
        assertThat(result.accepted()).isTrue();
        assertThat(result.callsTool()).isFalse();
        assertThat(result.text()).isEqualTo("fixture-ok:" + NONCE);
        assertThat(ToolFixtureContract.evaluate(protocol, followup(protocol, WRONG_ID, RESULT)).outcome()).isEqualTo("invalid_tool_result");
        assertThat(ToolFixtureContract.evaluate(protocol, followup(protocol, ID, "bad")).outcome()).isEqualTo("invalid_tool_result");
        JSONObject missingChoice = initial(protocol);
        missingChoice.remove("tool_choice");
        assertThat(ToolFixtureContract.evaluate(protocol, missingChoice).outcome()).isEqualTo("invalid_tool_selection");
    }

    @ParameterizedTest
    @EnumSource(value = MockerProtocol.class, names = {"OPENAI_CHAT_COMPLETIONS", "OPENAI_RESPONSES", "ANTHROPIC_MESSAGES"})
    void experimentalProfilesKeepTheSameDecisionAndNameTheIncorrectField(MockerProtocol protocol) {
        for (String profile : List.of("typed", "parameter")) {
            JSONObject request = followup(protocol, WRONG_ID, RESULT);
            String field = protocol == MockerProtocol.OPENAI_RESPONSES ? "input" : "messages";
            request.getJSONArray(field).getJSONObject(0).put("content", "tool-fixture-" + profile + ":" + NONCE);
            var decision = ToolFixtureContract.evaluate(protocol, request);
            assertThat(decision.profile().name()).isEqualToIgnoringCase(profile);
            assertThat(decision.outcome()).isEqualTo("invalid_tool_result");
            assertThat(decision.param()).isEqualTo(switch (protocol) {
                case OPENAI_CHAT_COMPLETIONS -> "messages[2].tool_call_id";
                case OPENAI_RESPONSES -> "input[2].call_id";
                case ANTHROPIC_MESSAGES -> "messages[2].content[0].tool_use_id";
                default -> throw new AssertionError();
            });
        }
    }

    @Test
    void projectsOnlySyntheticValuesAndDistinguishesNullFromAbsence() {
        JSONObject projected = (JSONObject) ToolFixtureEvidence.project(JSONObject.of("stream", false, "input", null,
                "temperature", 0, "content", "do not log this", "api_key", "private", "arguments", "{\"nonce\":\"" + NONCE + "\"}"), 0);
        assertThat(projected).containsEntry("stream", false).containsEntry("input", null).containsEntry("temperature", 0)
                .containsEntry("content", "[redacted]").containsEntry("_unrecordedKeyCount", 1);
        assertThat(projected.toJSONString()).doesNotContain("do not log this", "private", "api_key");
        assertThat(projected.getString("arguments")).contains(NONCE);
        assertThat(ToolFixtureContract.reserved("92012")).isFalse();
        assertThat(ToolFixtureContract.matches("93003", MockerProtocol.OPENAI_RESPONSES)).isFalse();
        assertThat(ToolFixtureContract.evaluate(MockerProtocol.OPENAI_RESPONSES, JSONObject.of("input", "non-synthetic")).nonce()).isNull();
    }

    private static JSONObject initial(MockerProtocol protocol) {
        JSONObject fn = JSONObject.of("name", TOOL);
        JSONObject wrapped = JSONObject.of("type", "function", "function", fn);
        JSONObject flat = JSONObject.of("type", "function", "name", TOOL);
        return switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> JSONObject.of("messages", JSONArray.of(user()), "tools", JSONArray.of(wrapped), "tool_choice", wrapped);
            case OPENAI_RESPONSES -> JSONObject.of("input", PROMPT, "tools", JSONArray.of(flat), "tool_choice", flat);
            case ANTHROPIC_MESSAGES -> JSONObject.of("messages", JSONArray.of(user()), "tools", JSONArray.of(fn),
                    "tool_choice", JSONObject.of("type", "tool", "name", TOOL));
            default -> throw new IllegalArgumentException();
        };
    }

    private static JSONObject followup(MockerProtocol protocol, String resultId, String value) {
        JSONObject args = JSONObject.of("nonce", NONCE);
        return switch (protocol) {
            case OPENAI_CHAT_COMPLETIONS -> JSONObject.of("messages", JSONArray.of(user(), JSONObject.of("role", "assistant", "tool_calls", JSONArray.of(
                    JSONObject.of("id", ID, "type", "function", "function", JSONObject.of("name", TOOL, "arguments", args.toJSONString())))),
                    JSONObject.of("role", "tool", "tool_call_id", resultId, "content", value)));
            case OPENAI_RESPONSES -> JSONObject.of("input", JSONArray.of(user(), JSONObject.of("type", "function_call", "name", TOOL, "call_id", ID,
                    "arguments", args.toJSONString()), JSONObject.of("type", "function_call_output", "call_id", resultId, "output", value)));
            case ANTHROPIC_MESSAGES -> JSONObject.of("messages", JSONArray.of(user(), JSONObject.of("role", "assistant", "content", JSONArray.of(
                    JSONObject.of("type", "tool_use", "id", ID, "name", TOOL, "input", args))), JSONObject.of("role", "user", "content", JSONArray.of(
                    JSONObject.of("type", "tool_result", "tool_use_id", resultId, "content", value)))));
            default -> throw new IllegalArgumentException();
        };
    }

    private static JSONObject user() { return JSONObject.of("role", "user", "content", PROMPT); }
}

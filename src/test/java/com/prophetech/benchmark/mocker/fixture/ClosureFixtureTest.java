package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ClosureFixtureTest {
    private static final String NONCE = "0123456789abcdef0123456789abcdef";

    @Test
    void reasoningEvidenceKeepsOnlyAllowedEnumsAndSeparatesUnsupportedFromInvalid() {
        var request = JSONObject.of("input", "feature-fixture:expand-reason-unsupported:" + NONCE,
                "reasoning", JSONObject.of("effort", "low", "summary", "private-unrecognized"));
        var probe = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, request);
        assertEquals("low", probe.observed().get("reasoning.effort"));
        assertEquals("[other]", probe.observed().get("reasoning.summary"));
        assertEquals("unsupported_parameter", probe.errorDetails(MockerProtocol.OPENAI_RESPONSES, false).get("code"));
    }

    @Test
    void opaqueEvidenceChecksActualTokenWithoutLoggingIt() {
        var input = JSONArray.of(JSONObject.of("type", "reasoning", "encrypted_content", "fixture-opaque-" + NONCE),
                JSONObject.of("type", "function_call_output", "call_id", "call_fixture_" + NONCE, "output", "fixture-result"),
                JSONObject.of("role", "user", "content", "feature-fixture:expand-reason-replay:" + NONCE));
        var probe = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, JSONObject.of("input", input));
        assertNull(probe.errorParam());
        assertTrue(probe.observed().getBooleanValue("opaqueRetained"));
        assertFalse(probe.observed().toJSONString().contains(NONCE));
    }

    @Test
    void refusalAndTruncationHaveDifferentTerminalEvents() {
        var cut = FixtureWire.terminal(MockerProtocol.OPENAI_RESPONSES, NONCE, "fixture", true);
        var refused = FixtureWire.terminal(MockerProtocol.OPENAI_RESPONSES, NONCE, "fixture", false);
        assertEquals("response.incomplete", cut.events().getLast().eventName());
        assertEquals("response.completed", refused.events().getLast().eventName());
        assertEquals("max_output_tokens", cut.body().getJSONObject("incomplete_details").get("reason"));
    }
}

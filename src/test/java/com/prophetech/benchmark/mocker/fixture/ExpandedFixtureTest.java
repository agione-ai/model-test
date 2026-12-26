package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ExpandedFixtureTest {
    private static final String NONCE = "0123456789abcdef0123456789abcdef";

    private JSONObject request(String scenario, JSONObject extra) {
        var body = JSONObject.of("input", "feature-fixture:" + scenario + ":" + NONCE);
        body.putAll(extra);
        return body;
    }

    @Test
    void parameterEvidenceSeparatesAbsentFromNullAndReportsRealInvalidField() {
        var missing = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, request("expand-params", JSONObject.of("unlisted", 0.2)));
        assertFalse(missing.observed().containsKey("top_p"));
        assertFalse(missing.observed().containsKey("unlisted"));
        var bad = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, request("expand-params", JSONObject.of("top_p", null)));
        assertEquals("[null]", bad.observed().get("top_p"));
        assertEquals("top_p", bad.errorParam());
        assertEquals("top_p", bad.errorDetails(MockerProtocol.OPENAI_RESPONSES, false).getString("param"));
    }

    @Test
    void toolResultsAreMatchedByIdAndRejectDuplicateIds() {
        var alpha = JSONObject.of("type", "function_call_output", "call_id", "call_" + NONCE + "_alpha", "output", "scene3_alpha");
        var beta = JSONObject.of("type", "function_call_output", "call_id", "call_" + NONCE + "_beta", "output", "scene3_beta");
        var marker = JSONObject.of("role", "user", "content", "feature-fixture:expand-multi-result:" + NONCE);
        var reversed = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, JSONObject.of("input", JSONArray.of(beta, alpha, marker)));
        assertNull(reversed.errorParam());
        var duplicate = ExpandedFixture.parse(MockerProtocol.OPENAI_RESPONSES, JSONObject.of("input", JSONArray.of(alpha, alpha, marker)));
        assertEquals("input", duplicate.errorParam());
    }

    @Test
    void chatToolEvidenceDistinguishesNullAndMissingContentWithoutRecordingText() {
        var assistant = JSONObject.of("role", "assistant", "content", null);
        var mark = JSONObject.of("role", "user", "content", "feature-fixture:expand-multi-result:" + NONCE);
        var body = JSONObject.of("messages", JSONArray.of(assistant, mark));
        assertEquals("null", ExpandedFixture.parse(MockerProtocol.OPENAI_CHAT_COMPLETIONS, body)
                .observed().get("assistantContentShape"));
        assistant.remove("content");
        assertEquals("absent", ExpandedFixture.parse(MockerProtocol.OPENAI_CHAT_COMPLETIONS, body)
                .observed().get("assistantContentShape"));
        assistant.put("content", "not for evidence");
        assertEquals("other", ExpandedFixture.parse(MockerProtocol.OPENAI_CHAT_COMPLETIONS, body)
                .observed().get("assistantContentShape"));
    }
}

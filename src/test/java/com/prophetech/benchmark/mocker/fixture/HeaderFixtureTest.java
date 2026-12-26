package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(OutputCaptureExtension.class)
class HeaderFixtureTest {
    private static final String NONCE = "0123456789abcdef0123456789abcdef";

    @Test
    void syntheticMarkerAndHeadersAreScopedByProtocolAndScenario() {
        var body = JSONObject.of("input", "header-fixture:limited:" + NONCE);
        var fixture = HeaderFixture.parse(MockerProtocol.OPENAI_RESPONSES, body);
        assertNotNull(fixture);
        assertNull(HeaderFixture.parse(MockerProtocol.OPENAI_CHAT_COMPLETIONS, body));
        assertNull(HeaderFixture.parse(MockerProtocol.OPENAI_RESPONSES, JSONObject.of("input", "header-fixture:unknown:" + NONCE)));
        var messages = JSONObject.of("messages", JSONArray.of(JSONObject.of("role", "assistant", "content", "header-fixture:json:" + NONCE)));
        assertNull(HeaderFixture.parse(MockerProtocol.ANTHROPIC_MESSAGES, messages));
        assertEquals(HttpStatus.TOO_MANY_REQUESTS, fixture.status());
        assertEquals("30", fixture.responseHeaders(MockerProtocol.OPENAI_RESPONSES).getFirst("retry-after"));
        assertEquals("mock-" + NONCE, fixture.responseHeaders(MockerProtocol.ANTHROPIC_MESSAGES).getFirst("request-id"));
        assertNull(new HeaderFixture(NONCE, "fault").responseHeaders(MockerProtocol.OPENAI_RESPONSES).getFirst("retry-after"));
    }

    @Test
    void parameterAndQuotaProfilesDoNotShareTheRejectOracle() {
        var parameter = new HeaderFixture(NONCE, "parameter");
        var quota = new HeaderFixture(NONCE, "quota");
        assertEquals("temperature", parameter.errorDetails(MockerProtocol.OPENAI_RESPONSES, false).getString("param"));
        var messages = parameter.errorDetails(MockerProtocol.ANTHROPIC_MESSAGES, false);
        assertFalse(messages.containsKey("param"));
        assertEquals("temperature must be in [0, 0.2].", messages.getString("message"));
        assertEquals("SetLimitExceeded", quota.errorDetails(MockerProtocol.ANTHROPIC_MESSAGES, false).getString("code"));
        assertEquals("30", quota.responseHeaders(MockerProtocol.ANTHROPIC_MESSAGES).getFirst("retry-after"));
        assertNull(quota.responseHeaders(MockerProtocol.ANTHROPIC_MESSAGES).getFirst("x-should-retry"));
    }

    @Test
    void evidenceIncludesNeitherCallerCredentialNorUnrecognizedHeaderValue(CapturedOutput output) {
        var request = new MockHttpServletRequest();
        request.addHeader("Authorization", "Bearer upstream-not-for-logs");
        request.addHeader("X-Api-Key", "caller-not-for-logs");
        request.addHeader("X-Contract-Probe", "custom-not-for-logs");
        new HeaderFixture(NONCE, "json").record("93001", request, List.of("upstream-not-for-logs"));
        assertFalse(output.getOut().contains("not-for-logs"));
        assertTrue(output.getOut().contains("\"unexpectedCredentialPresent\":true"));
        assertTrue(output.getOut().contains("\"upstreamCredentialPresent\":true"));
    }
}

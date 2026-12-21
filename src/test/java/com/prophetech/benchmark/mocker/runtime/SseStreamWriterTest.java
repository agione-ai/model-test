package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.protocol.MockProtocolRenderer;
import com.prophetech.benchmark.mocker.protocol.SseFrame;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.OutputStream;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SseStreamWriterTest {

    @Test
    void writeFailureIsReportedAsInterruptedStream() {
        SseStreamWriter writer = new SseStreamWriter(new SseFrameFormatter());
        MockerStreamResult result = writer.write(brokenOutputStream(), plan(), renderer());

        assertFalse(result.success());
        assertTrue(result.interrupted());
    }

    private MockCompletionPlan plan() {
        return new MockCompletionPlan(
                "chatcmpl-test",
                1L,
                null,
                new JSONObject(),
                null,
                "hello",
                new TokenUsage(1, 0, 1),
                0,
                0,
                false,
                false,
                1,
                true,
                false
        );
    }

    private MockProtocolRenderer renderer() {
        return new MockProtocolRenderer() {
            @Override
            public MockerProtocol protocol() {
                return MockerProtocol.OPENAI_CHAT_COMPLETIONS;
            }

            @Override
            public JSONObject nonStream(MockCompletionPlan plan) {
                return new JSONObject();
            }

            @Override
            public List<SseFrame> stream(MockCompletionPlan plan) {
                return List.of(SseFrame.unnamed("{\"delta\":\"hello\"}", true));
            }

            @Override
            public JSONObject error(String message) {
                return new JSONObject();
            }
        };
    }

    private OutputStream brokenOutputStream() {
        return new OutputStream() {
            @Override
            public void write(int b) throws IOException {
                throw new IOException("client disconnected");
            }
        };
    }
}

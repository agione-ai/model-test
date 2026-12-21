package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerSample;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MinimaxSpeechT2aRendererTest {
    @Test
    void nonStreamReturnsMinimaxAudioHexPayload() {
        JSONObject requestBody = JSONObject.of(
                "text", "欢迎使用模型模拟器。",
                "audio_setting", JSONObject.of("sample_rate", 32_000, "bitrate", 128_000, "format", "mp3"),
                "output_format", "hex"
        );

        JSONObject response = new MinimaxSpeechT2aRenderer().nonStream(plan(requestBody, false));

        assertFalse(response.getJSONObject("data").getString("audio").isBlank());
        assertEquals(2, response.getJSONObject("data").getIntValue("status"));
        assertEquals(0, response.getJSONObject("base_resp").getIntValue("status_code"));
        assertEquals("mp3", response.getJSONObject("extra_info").getString("audio_format"));
        assertEquals(32_000, response.getJSONObject("extra_info").getIntValue("audio_sample_rate"));
    }

    @Test
    void nonStreamCanReturnUrlWhenRequested() {
        JSONObject requestBody = JSONObject.of(
                "text", "Create a short speech sample.",
                "audio_setting", JSONObject.of("format", "wav"),
                "output_format", "url"
        );

        JSONObject response = new MinimaxSpeechT2aRenderer().nonStream(plan(requestBody, false));

        String audio = response.getJSONObject("data").getString("audio");
        assertEquals("/media/mocker-audio.mp3", audio);
    }

    @Test
    void streamReturnsAudioChunksAndDoneMarker() {
        JSONObject requestBody = JSONObject.of("text", "Stream a local speech sample.", "stream", true);

        List<SseFrame> frames = new MinimaxSpeechT2aRenderer().stream(plan(requestBody, true));

        assertTrue(frames.size() > 1);
        JSONObject firstChunk = JSON.parseObject(frames.get(0).data());
        JSONObject lastChunk = JSON.parseObject(frames.get(frames.size() - 2).data());
        assertEquals(1, firstChunk.getJSONObject("data").getIntValue("status"));
        assertEquals(2, lastChunk.getJSONObject("data").getIntValue("status"));
        assertEquals("[DONE]", frames.get(frames.size() - 1).data());
    }

    private MockCompletionPlan plan(JSONObject requestBody, boolean stream) {
        ModelMockerConfig config = new ModelMockerConfig(
                "test",
                "MiniMax Speech Test Mocker",
                MockerProtocol.MINIMAX_SPEECH_T2A,
                "speech-2.8-hd",
                AccessKeyMode.ANY,
                List.of(),
                List.of(),
                List.of(),
                List.of(),
                StreamPacingMode.EVEN_DURATION,
                0,
                0,
                "mocker-samples/speech-rich.json",
                true
        );
        return new MockCompletionPlan(
                "mock-speech",
                1_700_000_000L,
                config,
                requestBody,
                new MockerSample("sample", "MINIMAX_SPEECH_T2A", List.of("ok"), List.of()),
                "ok",
                new TokenUsage(12, 0, 256),
                0,
                0,
                false,
                false,
                3,
                stream,
                false
        );
    }
}

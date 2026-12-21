package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;
import com.prophetech.benchmark.mocker.runtime.MockerSample;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class MediaProtocolRendererTest {

    @Test
    void volcImageRendererReturnsOfficialStyleUsageAndBase64Data() {
        JSONObject requestBody = JSONObject.of(
                "response_format", "b64_json",
                "size", "2048x2048",
                "n", 2
        );
        MockCompletionPlan plan = plan(MockerProtocol.VOLC_IMAGE_GENERATIONS, "doubao-seedream-5-0-260128", requestBody);

        JSONObject response = new VolcImageGenerationsRenderer().nonStream(plan);

        assertEquals("doubao-seedream-5-0-260128", response.getString("model"));
        assertEquals(2, response.getJSONArray("data").size());
        assertNotNull(response.getJSONArray("data").getJSONObject(0).getString("b64_json"));
        assertEquals(32_768, response.getJSONObject("usage").getIntValue("output_tokens"));
        assertEquals(32_768, response.getJSONObject("usage").getIntValue("total_tokens"));
    }

    @Test
    void aliVideoTaskRendererMapsSucceededTaskToDashScopeOutput() {
        JSONObject requestBody = JSONObject.of("duration", 6, "ratio", "9:16");
        MockCompletionPlan plan = plan(MockerProtocol.ALI_VIDEO_TASKS, "wan2.7-t2v", requestBody);
        MockerMediaTask task = new MockerMediaTask("task-test", "req-test", plan.config(), plan);
        task.markRunning();
        task.markSucceeded();

        JSONObject response = new AliVideoTaskRenderer().query(task);
        JSONObject output = response.getJSONObject("output");

        assertEquals("SUCCEEDED", output.getString("task_status"));
        assertEquals("/media/mocker-video.mp4", output.getString("video_url"));
        assertEquals(6, response.getJSONObject("usage").getIntValue("video_duration"));
        assertEquals("9:16", response.getJSONObject("usage").getString("video_ratio"));
    }

    @Test
    void volcVideoTaskRendererKeepsQueuedTaskWithoutVideoUrl() {
        MockCompletionPlan plan = plan(MockerProtocol.VOLC_VIDEO_TASKS, "doubao-seedance-2-0-260128", new JSONObject());
        MockerMediaTask task = new MockerMediaTask("cgt-test", "req-test", plan.config(), plan);

        JSONObject response = new VolcVideoTaskRenderer().query(task);

        assertEquals("queued", response.getString("status"));
        assertNull(response.getJSONObject("error"));
        assertNull(response.getJSONObject("content").getString("video_url"));
    }

    @Test
    void mediaAssetUrlUsesExplicitPublicBaseUrl() {
        String previous = System.getProperty("model.tester.public-base-url");
        try {
            System.setProperty("model.tester.public-base-url", "https://mocker.example.com/");
            assertEquals("https://mocker.example.com/media/mocker-image.png",
                    MediaProtocolJson.publicAssetUrl("/media/mocker-image.png"));
        } finally {
            if (previous == null) {
                System.clearProperty("model.tester.public-base-url");
            } else {
                System.setProperty("model.tester.public-base-url", previous);
            }
        }
    }

    private MockCompletionPlan plan(MockerProtocol protocol, String model, JSONObject requestBody) {
        ModelMockerConfig config = new ModelMockerConfig(
                "test",
                "Test Mocker",
                protocol,
                model,
                AccessKeyMode.ANY,
                List.of(),
                List.of(),
                List.of(),
                List.of(),
                StreamPacingMode.TOKEN_RATE,
                0,
                0,
                "mocker-samples/media-rich.json",
                true
        );
        return new MockCompletionPlan(
                "mock-test",
                1_700_000_000L,
                config,
                requestBody,
                new MockerSample("sample", "MEDIA", List.of("ok"), List.of()),
                "ok",
                new TokenUsage(0, 0, 2_048),
                0,
                0,
                false,
                false,
                1,
                false,
                false
        );
    }
}

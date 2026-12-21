package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTaskStatus;
import org.springframework.stereotype.Component;

@Component
public class VolcVideoTaskRenderer implements MockTaskProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.VOLC_VIDEO_TASKS;
    }

    @Override
    public JSONObject create(MockerMediaTask task) {
        return JSONObject.of("id", task.id());
    }

    @Override
    public JSONObject query(MockerMediaTask task) {
        JSONObject root = new JSONObject();
        root.put("id", task.id());
        root.put("model", task.config().model());
        root.put("status", MediaProtocolJson.volcStatus(task.status()));
        root.put("error", errorObject(task));
        root.put("created_at", MediaProtocolJson.epochSeconds(task.createdAt()));
        root.put("updated_at", MediaProtocolJson.epochSeconds(task.updatedAt()));
        root.put("content", content(task));
        root.put("seed", task.requestBody().getInteger("seed"));
        root.put("resolution", MediaProtocolJson.requestedResolution(task.requestBody()));
        root.put("ratio", MediaProtocolJson.requestedRatio(task.requestBody()));
        root.put("duration", MediaProtocolJson.requestedDurationSeconds(task.requestBody()));
        root.put("framespersecond", 24);
        root.put("generate_audio", task.requestBody().getBoolean("generate_audio") == null || task.requestBody().getBooleanValue("generate_audio"));
        root.put("usage", JSONObject.of(
                "completion_tokens", task.plan().usage().outputTokens(),
                "total_tokens", task.plan().usage().outputTokens()
        ));
        return root;
    }

    @Override
    public JSONObject notFound(String taskId) {
        return error("Video generation task not found: " + taskId);
    }

    @Override
    public JSONObject error(String message) {
        return MediaProtocolJson.protocolError("model_mocker_error", message);
    }

    private JSONObject content(MockerMediaTask task) {
        JSONObject content = new JSONObject();
        if (task.status() == MockerMediaTaskStatus.SUCCEEDED) {
            content.put("video_url", MediaProtocolJson.videoUrl(task));
            if (MediaProtocolJson.returnLastFrame(task.requestBody())) {
                content.put("last_frame_url", MediaProtocolJson.lastFrameUrl(task));
            }
        }
        return content;
    }

    private JSONObject errorObject(MockerMediaTask task) {
        if (task.status() != MockerMediaTaskStatus.FAILED && task.status() != MockerMediaTaskStatus.EXPIRED) {
            return null;
        }
        return JSONObject.of(
                "code", task.status() == MockerMediaTaskStatus.EXPIRED ? "TaskExpired" : "TaskFailed",
                "message", task.errorMessage()
        );
    }
}

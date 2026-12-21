package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTaskStatus;
import org.springframework.stereotype.Component;

@Component
public class AliVideoTaskRenderer implements MockTaskProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.ALI_VIDEO_TASKS;
    }

    @Override
    public JSONObject create(MockerMediaTask task) {
        return JSONObject.of(
                "request_id", task.requestId(),
                "output", JSONObject.of(
                        "task_id", task.id(),
                        "task_status", MediaProtocolJson.aliStatus(task.status())
                )
        );
    }

    @Override
    public JSONObject query(MockerMediaTask task) {
        JSONObject output = new JSONObject();
        output.put("task_id", task.id());
        output.put("task_status", MediaProtocolJson.aliStatus(task.status()));
        output.put("submit_time", MediaProtocolJson.isoTime(task.createdAt()));
        output.put("scheduled_time", MediaProtocolJson.isoTime(task.startedAt()));
        output.put("end_time", MediaProtocolJson.isoTime(task.endedAt()));
        if (task.status() == MockerMediaTaskStatus.SUCCEEDED) {
            output.put("video_url", MediaProtocolJson.videoUrl(task));
        }
        JSONObject error = MediaProtocolJson.aliError(task);
        if (error != null) {
            output.put("code", error.getString("code"));
            output.put("message", error.getString("message"));
        }

        return JSONObject.of(
                "request_id", task.requestId(),
                "output", output,
                "usage", JSONObject.of(
                        "video_count", task.status() == MockerMediaTaskStatus.SUCCEEDED ? 1 : 0,
                        "video_duration", MediaProtocolJson.requestedDurationSeconds(task.requestBody()),
                        "video_ratio", MediaProtocolJson.requestedRatio(task.requestBody())
                )
        );
    }

    @Override
    public JSONObject notFound(String taskId) {
        return JSONObject.of(
                "request_id", MockCompletionId.requestId(),
                "output", JSONObject.of(
                        "task_id", taskId,
                        "task_status", "UNKNOWN",
                        "code", "InvalidTaskId",
                        "message", "Task not found."
                )
        );
    }

    @Override
    public JSONObject error(String message) {
        return JSONObject.of(
                "request_id", MockCompletionId.requestId(),
                "code", "InvalidParameter",
                "message", message
        );
    }

    private static final class MockCompletionId {
        private static String requestId() {
            return MockCompletionPlan.newId("req");
        }
    }
}

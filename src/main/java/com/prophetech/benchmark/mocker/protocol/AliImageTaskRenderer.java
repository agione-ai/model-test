package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTaskStatus;
import org.springframework.stereotype.Component;

@Component
public class AliImageTaskRenderer implements MockTaskProtocolRenderer {
    private static final String DEFAULT_SIZE = "1024x1024";

    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.ALI_IMAGE_GENERATIONS;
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
            output.put("results", imageResults(task));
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
                        "image_count", task.status() == MockerMediaTaskStatus.SUCCEEDED
                                ? MediaProtocolJson.requestedImageCount(task.requestBody())
                                : 0
                )
        );
    }

    @Override
    public JSONObject notFound(String taskId) {
        return JSONObject.of(
                "request_id", requestId(),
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
                "request_id", requestId(),
                "code", "InvalidParameter",
                "message", message
        );
    }

    private JSONArray imageResults(MockerMediaTask task) {
        String size = MediaProtocolJson.requestedSize(task.requestBody(), DEFAULT_SIZE);
        JSONArray data = MediaProtocolJson.imageData(task.plan(), size, false);
        JSONArray results = new JSONArray();
        for (int index = 0; index < data.size(); index += 1) {
            JSONObject item = data.getJSONObject(index);
            results.add(JSONObject.of("url", item.getString("url")));
        }
        return results;
    }

    private String requestId() {
        return MockCompletionPlan.newId("req");
    }
}

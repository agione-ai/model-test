package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;

@Component
public class AliImageGenerationsRenderer implements MockProtocolRenderer {
    private static final String DEFAULT_SIZE = "1024x1024";

    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.ALI_IMAGE_GENERATIONS;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        String size = MediaProtocolJson.requestedSize(plan.requestBody(), DEFAULT_SIZE);
        boolean base64 = "b64_json".equalsIgnoreCase(plan.requestBody().getString("response_format"));
        JSONArray data = MediaProtocolJson.imageData(plan, size, base64);

        JSONObject root = new JSONObject();
        root.put("created", plan.createdEpochSeconds());
        root.put("data", data);
        root.put("usage", JSONObject.of("image_count", data.size()));
        return root;
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        frames.add(SseFrame.unnamed(JSON.toJSONString(nonStream(plan)), true));
        frames.add(SseFrame.unnamed("[DONE]", false));
        return frames;
    }

    @Override
    public JSONObject error(String message) {
        return MediaProtocolJson.protocolError("InvalidParameter", message);
    }
}

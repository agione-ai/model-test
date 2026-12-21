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
public class VolcImageGenerationsRenderer implements MockProtocolRenderer {
    private static final String DEFAULT_SIZE = "2048x2048";

    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.VOLC_IMAGE_GENERATIONS;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        String size = MediaProtocolJson.requestedSize(plan.requestBody(), DEFAULT_SIZE);
        boolean base64 = "b64_json".equalsIgnoreCase(plan.requestBody().getString("response_format"));
        JSONArray data = MediaProtocolJson.imageData(plan, size, base64);
        int outputTokens = MediaProtocolJson.imageOutputTokens(size, data.size());

        JSONObject root = new JSONObject();
        root.put("model", plan.config().model());
        root.put("created", plan.createdEpochSeconds());
        root.put("data", data);
        if (plan.requestBody().containsKey("tools")) {
            root.put("tools", plan.requestBody().getJSONArray("tools"));
        }
        root.put("usage", JSONObject.of(
                "generated_images", data.size(),
                "output_tokens", outputTokens,
                "total_tokens", outputTokens
        ));
        return root;
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        JSONObject full = nonStream(plan);
        JSONArray data = full.getJSONArray("data");
        List<SseFrame> frames = new ArrayList<>();
        for (int index = 0; index < data.size(); index += 1) {
            JSONObject chunk = new JSONObject();
            chunk.put("model", full.getString("model"));
            chunk.put("created", full.getLongValue("created"));
            chunk.put("data", JSONArray.of(data.getJSONObject(index)));
            frames.add(SseFrame.unnamed(JSON.toJSONString(chunk), true));
        }
        frames.add(SseFrame.unnamed(JSON.toJSONString(full), false));
        frames.add(SseFrame.unnamed("[DONE]", false));
        return frames;
    }

    @Override
    public JSONObject error(String message) {
        return MediaProtocolJson.protocolError("model_mocker_error", message);
    }
}

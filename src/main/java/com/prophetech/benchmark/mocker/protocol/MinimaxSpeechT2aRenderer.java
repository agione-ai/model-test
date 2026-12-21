package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;

@Component
public class MinimaxSpeechT2aRenderer implements MockProtocolRenderer {
    @Override
    public MockerProtocol protocol() {
        return MockerProtocol.MINIMAX_SPEECH_T2A;
    }

    @Override
    public JSONObject nonStream(MockCompletionPlan plan) {
        return SpeechProtocolJson.minimaxSuccess(plan);
    }

    @Override
    public List<SseFrame> stream(MockCompletionPlan plan) {
        List<SseFrame> frames = new ArrayList<>();
        int chunks = Math.max(1, Math.min(24, plan.contentChunkCount()));
        for (int index = 0; index < chunks; index += 1) {
            frames.add(SseFrame.unnamed(JSON.toJSONString(SpeechProtocolJson.minimaxStreamChunk(plan, index, chunks)), true));
        }
        frames.add(SseFrame.unnamed("[DONE]", false));
        return frames;
    }

    @Override
    public JSONObject error(String message) {
        return SpeechProtocolJson.minimaxError(message);
    }
}

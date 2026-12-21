package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;

import java.util.List;

public interface MockProtocolRenderer {
    MockerProtocol protocol();

    JSONObject nonStream(MockCompletionPlan plan);

    List<SseFrame> stream(MockCompletionPlan plan);

    JSONObject error(String message);
}

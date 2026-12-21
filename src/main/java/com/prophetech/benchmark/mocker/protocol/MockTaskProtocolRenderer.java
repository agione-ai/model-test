package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;

public interface MockTaskProtocolRenderer {
    MockerProtocol protocol();

    JSONObject create(MockerMediaTask task);

    JSONObject query(MockerMediaTask task);

    JSONObject notFound(String taskId);

    JSONObject error(String message);
}

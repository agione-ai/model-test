package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;

public record ToolCallSpec(
        String id,
        String name,
        JSONObject arguments,
        Object result
) {
}

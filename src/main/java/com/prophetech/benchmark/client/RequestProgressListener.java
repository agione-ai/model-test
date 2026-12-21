package com.prophetech.benchmark.client;

import com.prophetech.benchmark.model.RequestMetrics;

public interface RequestProgressListener {
    void onUpdate(String endpointName, RequestMetrics metrics);
}

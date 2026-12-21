package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;

import java.time.Instant;

public class MockerMediaTask {
    private final String id;
    private final String requestId;
    private final ModelMockerConfig config;
    private final JSONObject requestBody;
    private final MockCompletionPlan plan;
    private final Instant createdAt;
    private volatile Instant startedAt;
    private volatile Instant endedAt;
    private volatile Instant updatedAt;
    private volatile MockerMediaTaskStatus status = MockerMediaTaskStatus.QUEUED;
    private volatile String errorMessage;

    public MockerMediaTask(String id, String requestId, ModelMockerConfig config, MockCompletionPlan plan) {
        this.id = id;
        this.requestId = requestId;
        this.config = config;
        this.requestBody = plan.requestBody();
        this.plan = plan;
        this.createdAt = Instant.now();
        this.updatedAt = this.createdAt;
    }

    public String id() {
        return id;
    }

    public String requestId() {
        return requestId;
    }

    public ModelMockerConfig config() {
        return config;
    }

    public JSONObject requestBody() {
        return requestBody;
    }

    public MockCompletionPlan plan() {
        return plan;
    }

    public Instant createdAt() {
        return createdAt;
    }

    public Instant startedAt() {
        return startedAt;
    }

    public Instant endedAt() {
        return endedAt;
    }

    public Instant updatedAt() {
        return updatedAt;
    }

    public MockerMediaTaskStatus status() {
        return status;
    }

    public String errorMessage() {
        return errorMessage;
    }

    public boolean success() {
        return status == MockerMediaTaskStatus.SUCCEEDED;
    }

    public boolean terminal() {
        return status == MockerMediaTaskStatus.SUCCEEDED
                || status == MockerMediaTaskStatus.FAILED
                || status == MockerMediaTaskStatus.EXPIRED;
    }

    public synchronized void markRunning() {
        if (terminal()) {
            return;
        }
        status = MockerMediaTaskStatus.RUNNING;
        startedAt = Instant.now();
        updatedAt = startedAt;
    }

    public synchronized void markSucceeded() {
        if (terminal()) {
            return;
        }
        status = MockerMediaTaskStatus.SUCCEEDED;
        endedAt = Instant.now();
        updatedAt = endedAt;
    }

    public synchronized void markFailed(String message) {
        if (terminal()) {
            return;
        }
        status = MockerMediaTaskStatus.FAILED;
        errorMessage = message;
        endedAt = Instant.now();
        updatedAt = endedAt;
    }

    public synchronized void markExpired(String message) {
        if (terminal()) {
            return;
        }
        status = MockerMediaTaskStatus.EXPIRED;
        errorMessage = message;
        endedAt = Instant.now();
        updatedAt = endedAt;
    }
}

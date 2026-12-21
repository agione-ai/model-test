package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.monitoring.MockerMonitoringService;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMonitoringContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;

@Component
public class MockerMediaTaskStore {
    private static final Duration TASK_RETENTION = Duration.ofDays(7);
    private static final long DEFAULT_EXECUTION_EXPIRES_AFTER_SECONDS = 172_800L;
    private static final String GENERIC_FAILURE = "Model mocker task failed.";
    private static final String GENERIC_TIMEOUT = "Model mocker task expired.";

    private final ConcurrentMap<String, MockerMediaTask> tasks = new ConcurrentHashMap<>();
    private final ExecutorService mockerVirtualExecutor;
    private final MockerMonitoringService monitoringService;

    public MockerMediaTaskStore(
            @Qualifier("mockerVirtualExecutor") ExecutorService mockerVirtualExecutor,
            MockerMonitoringService monitoringService
    ) {
        this.mockerVirtualExecutor = mockerVirtualExecutor;
        this.monitoringService = monitoringService;
    }

    public MockerMediaTask create(ModelMockerConfig config, MockCompletionPlan plan, MockerMonitoringContext context) {
        cleanupExpiredTasks();
        MockerMediaTask task = new MockerMediaTask(
                MockCompletionPlan.newId(taskIdPrefix(config.protocol())),
                MockCompletionPlan.newId("req"),
                config,
                plan
        );
        tasks.put(task.id(), task);
        mockerVirtualExecutor.execute(() -> runTask(task, context));
        return task;
    }

    public Optional<MockerMediaTask> find(String mockerCode, String taskId) {
        cleanupExpiredTasks();
        MockerMediaTask task = tasks.get(taskId);
        if (task == null || !task.config().code().equals(mockerCode)) {
            return Optional.empty();
        }
        return Optional.of(task);
    }

    private void runTask(MockerMediaTask task, MockerMonitoringContext context) {
        monitoringService.virtualTaskStarted();
        boolean interrupted = false;
        try {
            // 异步任务以首 token 延迟模拟排队时间，以完成延迟模拟真实产物生成时间。
            long queuedDelayMs = Math.min(task.plan().firstTokenDelayMs(), task.plan().completionDelayMs());
            long timeoutMs = executionExpiresAfterMs(task.requestBody());
            sleepBounded(queuedDelayMs, timeoutMs);
            if (task.plan().firstTokenError()) {
                task.markFailed(GENERIC_FAILURE);
                return;
            }
            if (queuedDelayMs >= timeoutMs) {
                task.markExpired(GENERIC_TIMEOUT);
                return;
            }

            task.markRunning();
            long remainingDelayMs = Math.max(0L, task.plan().completionDelayMs() - queuedDelayMs);
            sleepBounded(remainingDelayMs, Math.max(0L, timeoutMs - queuedDelayMs));
            if (task.plan().completionDelayMs() >= timeoutMs) {
                task.markExpired(GENERIC_TIMEOUT);
            } else if (task.plan().completionError()) {
                task.markFailed(GENERIC_FAILURE);
            } else {
                task.markSucceeded();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            interrupted = true;
            task.markFailed(GENERIC_FAILURE);
        } finally {
            monitoringService.recordCompletion(context, task.plan(), task.success(), interrupted || !task.success());
            monitoringService.virtualTaskFinished();
        }
    }

    private long executionExpiresAfterMs(JSONObject requestBody) {
        long seconds = DEFAULT_EXECUTION_EXPIRES_AFTER_SECONDS;
        if (requestBody != null && requestBody.getLong("execution_expires_after") != null) {
            seconds = Math.max(1L, requestBody.getLongValue("execution_expires_after"));
        }
        return seconds * 1000L;
    }

    private void sleepBounded(long requestedMs, long remainingTimeoutMs) throws InterruptedException {
        long millis = Math.max(0L, Math.min(requestedMs, remainingTimeoutMs));
        if (millis > 0L) {
            Thread.sleep(millis);
        }
    }

    private void cleanupExpiredTasks() {
        Instant cutoff = Instant.now().minus(TASK_RETENTION);
        tasks.entrySet().removeIf(entry -> entry.getValue().createdAt().isBefore(cutoff));
    }

    private String taskIdPrefix(MockerProtocol protocol) {
        if (protocol == MockerProtocol.ALI_IMAGE_GENERATIONS || protocol == MockerProtocol.ALI_VIDEO_TASKS) {
            return "task";
        }
        return "cgt";
    }
}

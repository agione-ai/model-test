package com.prophetech.benchmark.service;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.model.RequestMetrics;
import com.prophetech.benchmark.model.dto.*;
import com.prophetech.benchmark.persistence.entity.BenchmarkTaskEntity;
import com.prophetech.benchmark.persistence.mapper.BenchmarkTaskMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.regex.Pattern;

@Service
public class BenchmarkTaskService {
    private static final String MASKED = "****";
    private static final Pattern API_TOKEN_PATTERN = Pattern.compile("(?i)(?:sk|ak)-[A-Za-z0-9_-]{16,}");
    private static final Pattern SENSITIVE_KEY_PATTERN = Pattern.compile(
            "(?i)(api[_-]?key|authorization|x-api-key|password|secret)"
    );

    private final Map<String, TaskRuntimeState> runtimeStates = new ConcurrentHashMap<>();
    private final Map<String, Map<String, SseEmitter>> emitters = new ConcurrentHashMap<>();
    private final BenchmarkOrchestratorService orchestratorService;
    private final InspectionOrchestratorService inspectionOrchestratorService;
    private final BenchmarkTaskMapper taskMapper;
    private final ExecutorService benchmarkTaskExecutor;
    private final ModelRegistryService modelRegistryService;
    private final int historyLimit;

    public BenchmarkTaskService(
            BenchmarkOrchestratorService orchestratorService,
            InspectionOrchestratorService inspectionOrchestratorService,
            BenchmarkTaskMapper taskMapper,
            ExecutorService benchmarkTaskExecutor,
            ModelRegistryService modelRegistryService,
            @Value("${benchmark.history-limit:20}") int historyLimit
    ) {
        this.orchestratorService = orchestratorService;
        this.inspectionOrchestratorService = inspectionOrchestratorService;
        this.taskMapper = taskMapper;
        this.benchmarkTaskExecutor = benchmarkTaskExecutor;
        this.modelRegistryService = modelRegistryService;
        this.historyLimit = historyLimit;
    }

    public BenchmarkTaskResponseDto createTask(BenchmarkRequestDto request) {
        String taskId = UUID.randomUUID().toString();
        BenchmarkRequestDto resolvedRequest = resolveCompareRequestSecrets(request);
        BenchmarkRequestDto maskedRequest = maskRequest(resolvedRequest);
        BenchmarkTaskEntity entity = new BenchmarkTaskEntity();
        entity.setTaskId(taskId);
        entity.setTaskType("COMPARE");
        entity.setStatus(TaskStatus.PENDING.name());
        entity.setCreatedAt(Instant.now().toString());
        entity.setEndpointAName(resolvedRequest.endpointA().name());
        entity.setEndpointBName(resolvedRequest.endpointB().name());
        entity.setPromptPreview(preview(resolvedRequest.prompt()));
        entity.setRequestJson(JSON.toJSONString(maskedRequest));
        taskMapper.insert(entity);

        runtimeStates.put(taskId, new TaskRuntimeState("COMPARE", maskedRequest));
        benchmarkTaskExecutor.submit(() -> runCompareTask(taskId, resolvedRequest));
        return getTask(taskId);
    }

    public BenchmarkTaskResponseDto createInspectionTask(InspectionRequestDto request) {
        String taskId = UUID.randomUUID().toString();
        BenchmarkTaskEntity entity = new BenchmarkTaskEntity();
        entity.setTaskId(taskId);
        entity.setTaskType("INSPECTION");
        entity.setStatus(TaskStatus.PENDING.name());
        entity.setCreatedAt(Instant.now().toString());
        entity.setEndpointAName("巡检模型集");
        entity.setEndpointBName("-");
        entity.setPromptPreview(preview(request.prompt()));
        entity.setRequestJson(JSON.toJSONString(request));
        taskMapper.insert(entity);

        runtimeStates.put(taskId, new TaskRuntimeState("INSPECTION", request));
        benchmarkTaskExecutor.submit(() -> runInspectionTask(taskId, request));
        return getTask(taskId);
    }

    public BenchmarkTaskResponseDto getTask(String taskId) {
        BenchmarkTaskEntity entity = requireTask(taskId);
        return toResponse(entity);
    }

    public List<TaskHistoryItemDto> history() {
        return taskMapper.findRecent(historyLimit).stream()
                .map(entity -> {
                    String endpointAModel = "";
                    String endpointBModel = "";
                    if ("COMPARE".equals(entity.getTaskType())) {
                        BenchmarkRequestDto request = JSON.parseObject(entity.getRequestJson(), BenchmarkRequestDto.class);
                        endpointAModel = request == null || request.endpointA() == null ? "" : request.endpointA().model();
                        endpointBModel = request == null || request.endpointB() == null ? "" : request.endpointB().model();
                    }
                    return new TaskHistoryItemDto(
                            entity.getTaskId(),
                            entity.getTaskType(),
                            entity.getStatus(),
                            Instant.parse(entity.getCreatedAt()),
                            entity.getEndpointAName(),
                            endpointAModel,
                            entity.getEndpointBName(),
                            endpointBModel,
                            entity.getPromptPreview(),
                            entity.getCsvPath() == null ? null : "/api/benchmarks/" + entity.getTaskId() + "/csv"
                    );
                })
                .toList();
    }

    public Path csvPath(String taskId) {
        BenchmarkTaskEntity entity = requireTask(taskId);
        if (entity.getCsvPath() == null) {
            throw new IllegalArgumentException("CSV not found for task: " + taskId);
        }
        Path path = Path.of(entity.getCsvPath());
        if (!Files.exists(path)) {
            throw new IllegalArgumentException("CSV file missing for task: " + taskId);
        }
        return path;
    }

    public SseEmitter subscribe(String taskId) {
        requireTask(taskId);
        SseEmitter emitter = new SseEmitter(0L);
        String emitterId = UUID.randomUUID().toString();
        emitters.computeIfAbsent(taskId, key -> new ConcurrentHashMap<>()).put(emitterId, emitter);
        emitter.onCompletion(() -> removeEmitter(taskId, emitterId));
        emitter.onTimeout(() -> removeEmitter(taskId, emitterId));
        emitter.onError(error -> removeEmitter(taskId, emitterId));
        return emitter;
    }

    public void publishCompareProgress(String taskId, String endpointKey, RequestMetrics metrics) {
        TaskRuntimeState state = runtimeStates.get(taskId);
        if (state != null) {
            if ("endpointA".equals(endpointKey)) {
                state.singleA = metrics;
            } else {
                state.singleB = metrics;
            }
        }
        publishEvent(taskId, new TaskEventDto(endpointKey + "_delta", taskId, "COMPARE", endpointKey, "RUNNING", metrics, null));
    }

    public void updateComparePartialResult(String taskId, RequestMetrics singleA, RequestMetrics singleB) {
        BenchmarkResultDto partial = new BenchmarkResultDto(
                "COMPARE",
                new SingleComparisonDto(singleA, singleB),
                null,
                null,
                "/api/benchmarks/" + taskId + "/csv"
        );
        taskMapper.updateProgress(taskId, maskSensitiveJson(JSON.toJSONString(partial)), null);
    }

    public void publishInspectionQueued(String taskId, String modelName) {
        publishEvent(taskId, new TaskEventDto("inspection_model_queued", taskId, "INSPECTION", modelName, "QUEUED", null, null));
    }

    public void publishInspectionStarted(String taskId, String modelName) {
        publishEvent(taskId, new TaskEventDto("inspection_model_started", taskId, "INSPECTION", modelName, "RUNNING", null, null));
    }

    public void publishInspectionProgress(String taskId, RequestMetrics metrics) {
        publishEvent(taskId, new TaskEventDto("inspection_model_progress", taskId, "INSPECTION", metrics.endpointName(), "RUNNING", metrics, null));
    }

    public void publishInspectionCompleted(String taskId, RequestMetrics metrics) {
        publishEvent(taskId, new TaskEventDto("inspection_model_completed", taskId, "INSPECTION", metrics.endpointName(), metrics.success() ? "SUCCESS" : "FAILED", metrics, null));
    }

    public void publishInspectionFailed(String taskId, String modelName, String message) {
        publishEvent(taskId, new TaskEventDto("inspection_model_failed", taskId, "INSPECTION", modelName, "FAILED", null, message));
    }

    public void publishInspectionTaskCompleted(String taskId) {
        publishEvent(taskId, new TaskEventDto("inspection_task_completed", taskId, "INSPECTION", null, "SUCCESS", null, null));
    }

    public void publishInspectionTaskFailed(String taskId, String message) {
        publishEvent(taskId, new TaskEventDto("inspection_task_failed", taskId, "INSPECTION", null, "FAILED", null, message));
    }

    public void updateInspectionPartialResult(String taskId, List<RequestMetrics> items) {
        long successCount = items.stream().filter(RequestMetrics::success).count();
        BenchmarkResultDto partial = new BenchmarkResultDto(
                "INSPECTION",
                null,
                null,
                new InspectionResultDto(items.size(), (int) successCount, items.size() - (int) successCount, items),
                "/api/benchmarks/" + taskId + "/csv"
        );
        taskMapper.updateProgress(taskId, maskSensitiveJson(JSON.toJSONString(partial)), null);
    }

    public synchronized void appendInspectionPartialResult(String taskId, RequestMetrics metrics) {
        TaskRuntimeState state = runtimeStates.get(taskId);
        if (state == null) {
            return;
        }
        state.inspectionItems.removeIf(item -> item.endpointName().equals(metrics.endpointName()));
        state.inspectionItems.add(metrics);
        updateInspectionPartialResult(taskId, List.copyOf(state.inspectionItems));
    }

    public synchronized void mergeInspectionProgress(String taskId, RequestMetrics metrics) {
        TaskRuntimeState state = runtimeStates.get(taskId);
        if (state == null) {
            return;
        }
        state.inspectionItems.removeIf(item -> item.endpointName().equals(metrics.endpointName()));
        state.inspectionItems.add(metrics);
        updateInspectionPartialResult(taskId, List.copyOf(state.inspectionItems));
    }

    public synchronized void markInspectionQueued(String taskId, String modelName) {
        TaskRuntimeState state = runtimeStates.get(taskId);
        if (state == null) {
            return;
        }
        state.inspectionItems.removeIf(item -> item.endpointName().equals(modelName));
        state.inspectionItems.add(new RequestMetrics(
                "inspection",
                modelName,
                1,
                false,
                false,
                null,
                0,
                0,
                0,
                0,
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                false,
                null,
                null,
                null,
                false,
                "text",
                null,
                null,
                null
        ));
        updateInspectionPartialResult(taskId, List.copyOf(state.inspectionItems));
    }

    public synchronized void markInspectionStarted(String taskId, String modelName) {
        markInspectionQueued(taskId, modelName);
    }

    public synchronized void markInspectionFailed(String taskId, String modelName, String message) {
        TaskRuntimeState state = runtimeStates.get(taskId);
        if (state == null) {
            return;
        }
        state.inspectionItems.removeIf(item -> item.endpointName().equals(modelName));
        state.inspectionItems.add(new RequestMetrics(
                "inspection",
                modelName,
                1,
                false,
                false,
                null,
                0,
                0,
                0,
                0,
                message,
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                null,
                false,
                null,
                null,
                null,
                false,
                "text",
                null,
                null,
                null
        ));
        updateInspectionPartialResult(taskId, List.copyOf(state.inspectionItems));
    }

    public synchronized void completeInspectionTask(String taskId) {
        publishInspectionTaskCompleted(taskId);
        completeEmitters(taskId);
    }

    public synchronized void failInspectionTask(String taskId, String message) {
        publishInspectionTaskFailed(taskId, message);
        completeEmitters(taskId);
    }

    public synchronized void trackInspectionProgress(String taskId, RequestMetrics metrics) {
        mergeInspectionProgress(taskId, metrics);
    }

    public synchronized void trackInspectionCompleted(String taskId, RequestMetrics metrics) {
        appendInspectionPartialResult(taskId, metrics);
    }

    public synchronized void trackInspectionQueued(String taskId, String modelName) {
        markInspectionQueued(taskId, modelName);
    }

    public synchronized void trackInspectionStarted(String taskId, String modelName) {
        markInspectionStarted(taskId, modelName);
    }

    public synchronized void trackInspectionFailed(String taskId, String modelName, String message) {
        markInspectionFailed(taskId, modelName, message);
    }

    public synchronized void finishInspectionStream(String taskId) {
        completeInspectionTask(taskId);
    }

    public synchronized void failInspectionStream(String taskId, String message) {
        failInspectionTask(taskId, message);
    }

    private void runCompareTask(String taskId, BenchmarkRequestDto request) {
        taskMapper.updateRunning(taskId, TaskStatus.RUNNING.name(), Instant.now().toString());
        try {
            Files.createDirectories(Path.of("reports"));
            BenchmarkResultDto result = orchestratorService.run(taskId, request, this);
            taskMapper.updateSuccess(taskId, TaskStatus.SUCCESS.name(), Instant.now().toString(),
                    maskSensitiveJson(JSON.toJSONString(result)), Path.of("reports", taskId + ".csv").toString());
            publishEvent(taskId, new TaskEventDto("task_completed", taskId, "COMPARE", null, "SUCCESS", null, null));
        } catch (Exception e) {
            taskMapper.updateFailure(taskId, TaskStatus.FAILED.name(), Instant.now().toString(), e.getMessage());
            publishEvent(taskId, new TaskEventDto("task_failed", taskId, "COMPARE", null, "FAILED", null, e.getMessage()));
        } finally {
            runtimeStates.remove(taskId);
            completeEmitters(taskId);
        }
    }

    private void runInspectionTask(String taskId, InspectionRequestDto request) {
        taskMapper.updateRunning(taskId, TaskStatus.RUNNING.name(), Instant.now().toString());
        try {
            Files.createDirectories(Path.of("reports"));
            InspectionResultDto inspection = inspectionOrchestratorService.run(taskId, request, this);
            BenchmarkResultDto result = new BenchmarkResultDto(
                    "INSPECTION",
                    null,
                    null,
                    inspection,
                    "/api/benchmarks/" + taskId + "/csv"
            );
            taskMapper.updateSuccess(taskId, TaskStatus.SUCCESS.name(), Instant.now().toString(),
                    maskSensitiveJson(JSON.toJSONString(result)), Path.of("reports", taskId + ".csv").toString());
            finishInspectionStream(taskId);
        } catch (Exception e) {
            taskMapper.updateFailure(taskId, TaskStatus.FAILED.name(), Instant.now().toString(), e.getMessage());
            failInspectionStream(taskId, e.getMessage());
        } finally {
            runtimeStates.remove(taskId);
        }
    }

    private void publishEvent(String taskId, TaskEventDto event) {
        Map<String, SseEmitter> taskEmitters = emitters.get(taskId);
        if (taskEmitters == null) {
            return;
        }
        taskEmitters.forEach((id, emitter) -> {
            try {
                emitter.send(SseEmitter.event().name(event.event()).data(event));
            } catch (IOException e) {
                removeEmitter(taskId, id);
            }
        });
    }

    private void completeEmitters(String taskId) {
        Map<String, SseEmitter> taskEmitters = emitters.remove(taskId);
        if (taskEmitters == null) {
            return;
        }
        taskEmitters.values().forEach(SseEmitter::complete);
    }

    private void removeEmitter(String taskId, String emitterId) {
        Map<String, SseEmitter> taskEmitters = emitters.get(taskId);
        if (taskEmitters == null) {
            return;
        }
        taskEmitters.remove(emitterId);
        if (taskEmitters.isEmpty()) {
            emitters.remove(taskId);
        }
    }

    private BenchmarkTaskEntity requireTask(String taskId) {
        BenchmarkTaskEntity entity = taskMapper.findByTaskId(taskId);
        if (entity == null) {
            throw new IllegalArgumentException("Task not found: " + taskId);
        }
        return entity;
    }

    private BenchmarkTaskResponseDto toResponse(BenchmarkTaskEntity entity) {
        Object request = "COMPARE".equals(entity.getTaskType())
                ? JSON.parseObject(entity.getRequestJson(), BenchmarkRequestDto.class)
                : JSON.parseObject(entity.getRequestJson(), InspectionRequestDto.class);
        BenchmarkResultDto result = entity.getResultJson() == null ? null : JSON.parseObject(entity.getResultJson(), BenchmarkResultDto.class);
        return new BenchmarkTaskResponseDto(
                entity.getTaskId(),
                entity.getTaskType(),
                entity.getStatus(),
                Instant.parse(entity.getCreatedAt()),
                entity.getStartedAt() == null ? null : Instant.parse(entity.getStartedAt()),
                entity.getFinishedAt() == null ? null : Instant.parse(entity.getFinishedAt()),
                entity.getErrorMessage(),
                request,
                result
        );
    }

    private String preview(String prompt) {
        return prompt.length() <= 60 ? prompt : prompt.substring(0, 60) + "...";
    }

    private BenchmarkRequestDto resolveCompareRequestSecrets(BenchmarkRequestDto request) {
        return new BenchmarkRequestDto(
                resolveEndpointSecrets(request.endpointA()),
                resolveEndpointSecrets(request.endpointB()),
                request.prompt(),
                request.maxTokens(),
                request.concurrency(),
                request.connectTimeoutSeconds(),
                request.readTimeoutSeconds(),
                request.writeTimeoutSeconds()
        );
    }

    private EndpointRequestDto resolveEndpointSecrets(EndpointRequestDto endpoint) {
        String apiKey = endpoint.apiKey();
        if ((apiKey == null || apiKey.isBlank()) && endpoint.modelRegistryId() != null && !endpoint.modelRegistryId().isBlank()) {
            apiKey = modelRegistryService.decryptApiKey(modelRegistryService.requireEnabled(endpoint.modelRegistryId()));
        }
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(endpoint.name() + " 缺少 API Key，且未绑定可用的模型管理密钥");
        }
        return new EndpointRequestDto(
                endpoint.name(),
                endpoint.baseUrl(),
                apiKey,
                endpoint.model(),
                endpoint.protocol(),
                endpoint.authMode(),
                endpoint.requestPath(),
                endpoint.requestHeaders(),
                endpoint.requestBody(),
                endpoint.modelRegistryId()
        );
    }

    private BenchmarkRequestDto maskRequest(BenchmarkRequestDto request) {
        return new BenchmarkRequestDto(
                maskEndpoint(request.endpointA()),
                maskEndpoint(request.endpointB()),
                request.prompt(),
                request.maxTokens(),
                request.concurrency(),
                request.connectTimeoutSeconds(),
                request.readTimeoutSeconds(),
                request.writeTimeoutSeconds()
        );
    }

    private EndpointRequestDto maskEndpoint(EndpointRequestDto endpoint) {
        return new EndpointRequestDto(
                endpoint.name(),
                endpoint.baseUrl(),
                maskApiKey(endpoint.apiKey()),
                endpoint.model(),
                endpoint.protocol(),
                endpoint.authMode(),
                endpoint.requestPath(),
                maskSensitiveHeaders(endpoint.requestHeaders()),
                endpoint.requestBody(),
                endpoint.modelRegistryId()
        );
    }

    private String maskApiKey(String apiKey) {
        if (apiKey == null || apiKey.isBlank()) {
            return apiKey;
        }
        return MASKED;
    }

    private String maskSensitiveHeaders(String headersText) {
        if (headersText == null || headersText.isBlank()) {
            return headersText;
        }
        try {
            JSONObject headers = JSON.parseObject(headersText);
            if (headers == null) {
                return headersText;
            }
            for (String key : headers.keySet()) {
                String normalized = key.toLowerCase();
                if ("authorization".equals(normalized) || "x-api-key".equals(normalized) || "api-key".equals(normalized)) {
                    headers.put(key, MASKED);
                }
            }
            return JSON.toJSONString(headers);
        } catch (Exception e) {
            return headersText;
        }
    }

    /**
     * 结果报文可能包含上游错误回包或用户自定义字段，统一做二次脱敏后再落库。
     * 不能只依赖请求对象脱敏，因为错误响应中可能回显 Authorization 或 API Key。
     */
    private String maskSensitiveJson(String jsonText) {
        if (jsonText == null || jsonText.isBlank()) {
            return jsonText;
        }
        try {
            Object value = JSON.parse(jsonText);
            return JSON.toJSONString(redactJsonValue(value, null));
        } catch (Exception ignored) {
            return API_TOKEN_PATTERN.matcher(jsonText).replaceAll(MASKED);
        }
    }

    private Object redactJsonValue(Object value, String key) {
        if (value instanceof JSONObject object) {
            for (String childKey : object.keySet()) {
                Object childValue = object.get(childKey);
                object.put(childKey, redactJsonValue(childValue, childKey));
            }
            return object;
        }
        if (value instanceof JSONArray array) {
            for (int index = 0; index < array.size(); index += 1) {
                array.set(index, redactJsonValue(array.get(index), key));
            }
            return array;
        }
        if (value instanceof String text) {
            if (key != null && SENSITIVE_KEY_PATTERN.matcher(key).find()) {
                return MASKED;
            }
            return API_TOKEN_PATTERN.matcher(text).replaceAll(MASKED);
        }
        return value;
    }

    private enum TaskStatus {
        PENDING,
        RUNNING,
        SUCCESS,
        FAILED
    }

    private static final class TaskRuntimeState {
        private final String taskType;
        private final Object request;
        private final List<RequestMetrics> inspectionItems = new java.util.ArrayList<>();
        private RequestMetrics singleA;
        private RequestMetrics singleB;

        private TaskRuntimeState(String taskType, Object request) {
            this.taskType = taskType;
            this.request = request;
        }
    }
}

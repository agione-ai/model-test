package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.monitoring.MockerMonitoringService;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMonitoringContext;
import com.prophetech.benchmark.mocker.protocol.MockProtocolRenderer;
import com.prophetech.benchmark.mocker.protocol.MockProtocolRendererRegistry;
import com.prophetech.benchmark.mocker.protocol.MockTaskProtocolRenderer;
import com.prophetech.benchmark.mocker.protocol.MockTaskProtocolRendererRegistry;
import com.prophetech.benchmark.mocker.service.ModelMockerService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.time.Instant;
import java.util.concurrent.ExecutorService;

@Service
public class ModelMockerRuntimeService {
    private static final String GENERIC_AUTH_FAILURE = "Invalid model mocker access key.";
    private static final String GENERIC_RUNTIME_FAILURE = "Model mocker interrupted the response.";

    private final ModelMockerService mockerService;
    private final MockCompletionPlanner planner;
    private final MockProtocolRendererRegistry rendererRegistry;
    private final MockTaskProtocolRendererRegistry taskRendererRegistry;
    private final MockerAccessKeyValidator accessKeyValidator;
    private final SseStreamWriter streamWriter;
    private final MockerMediaTaskStore taskStore;
    private final MockerMonitoringService monitoringService;
    private final ExecutorService mockerVirtualExecutor;

    public ModelMockerRuntimeService(
            ModelMockerService mockerService,
            MockCompletionPlanner planner,
            MockProtocolRendererRegistry rendererRegistry,
            MockTaskProtocolRendererRegistry taskRendererRegistry,
            MockerAccessKeyValidator accessKeyValidator,
            SseStreamWriter streamWriter,
            MockerMediaTaskStore taskStore,
            MockerMonitoringService monitoringService,
            @Qualifier("mockerVirtualExecutor") ExecutorService mockerVirtualExecutor
    ) {
        this.mockerService = mockerService;
        this.planner = planner;
        this.rendererRegistry = rendererRegistry;
        this.taskRendererRegistry = taskRendererRegistry;
        this.accessKeyValidator = accessKeyValidator;
        this.streamWriter = streamWriter;
        this.taskStore = taskStore;
        this.monitoringService = monitoringService;
        this.mockerVirtualExecutor = mockerVirtualExecutor;
    }

    public ResponseEntity<StreamingResponseBody> handle(String mockerCode, String requestBodyText, HttpServletRequest request) {
        ModelMockerConfig config = mockerService.requireEnabledConfig(mockerCode);
        if (!accessKeyValidator.validate(config, request)) {
            MockerMonitoringContext context = monitoringService.begin(config, request, streamRequested(requestBodyText));
            monitoringService.recordAuthFailure(context);
            return json(HttpStatus.UNAUTHORIZED, errorPayload(config.protocol(), GENERIC_AUTH_FAILURE));
        }

        if (taskQueryRequested(config.protocol(), request)) {
            return queryTask(config, request);
        }
        if ("GET".equalsIgnoreCase(request.getMethod())) {
            return json(HttpStatus.METHOD_NOT_ALLOWED, errorPayload(config.protocol(), "GET is only supported for task query endpoints."));
        }
        if (taskCreateRequested(config.protocol(), request)) {
            return createTask(config, requestBodyText, request);
        }

        MockProtocolRenderer renderer = rendererRegistry.get(config.protocol());
        MockCompletionPlan plan = planner.plan(config, requestBodyText);
        MockerMonitoringContext context = monitoringService.begin(config, request, plan.stream());
        if (plan.stream()) {
            return stream(context, plan, renderer);
        }
        return nonStream(context, plan, renderer);
    }

    private ResponseEntity<StreamingResponseBody> createTask(ModelMockerConfig config, String requestBodyText, HttpServletRequest request) {
        MockTaskProtocolRenderer renderer = taskRendererRegistry.get(config.protocol());
        MockCompletionPlan plan = planner.plan(config, requestBodyText);
        MockerMonitoringContext context = monitoringService.begin(config, request, false);
        MockerMediaTask task = taskStore.create(config, plan, context);
        return json(HttpStatus.OK, renderer.create(task));
    }

    private ResponseEntity<StreamingResponseBody> queryTask(ModelMockerConfig config, HttpServletRequest request) {
        MockTaskProtocolRenderer renderer = taskRendererRegistry.get(config.protocol());
        MockerMonitoringContext context = monitoringService.begin(config, request, false);
        Instant startedAt = Instant.now();
        String taskId = taskIdFromPath(request);
        ResponseEntity<StreamingResponseBody> response = taskStore.find(config.code(), taskId)
                .map(task -> {
                    monitoringService.recordCompletion(context, new TokenUsage(0, 0, 0), true, false, null, elapsedMs(startedAt));
                    return json(HttpStatus.OK, renderer.query(task));
                })
                .orElseGet(() -> {
                    monitoringService.recordCompletion(context, new TokenUsage(0, 0, 0), false, false, null, elapsedMs(startedAt));
                    return json(HttpStatus.NOT_FOUND, renderer.notFound(taskId));
                });
        return response;
    }

    private ResponseEntity<StreamingResponseBody> nonStream(MockerMonitoringContext context, MockCompletionPlan plan, MockProtocolRenderer renderer) {
        boolean interrupted = plan.firstTokenError() || plan.completionError();
        HttpStatus status = interrupted ? HttpStatus.INTERNAL_SERVER_ERROR : HttpStatus.OK;
        StreamingResponseBody body = outputStream -> {
            monitoringService.virtualTaskStarted();
            try {
                Thread.sleep(plan.completionDelayMs());
                JSONObject payload = interrupted ? renderer.error(GENERIC_RUNTIME_FAILURE) : renderer.nonStream(plan);
                writeJson(outputStream, payload);
                monitoringService.recordCompletion(context, plan, !interrupted, interrupted);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                writeJson(outputStream, renderer.error(GENERIC_RUNTIME_FAILURE));
                monitoringService.recordCompletion(context, plan, false, true);
            } finally {
                monitoringService.virtualTaskFinished();
            }
        };
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body);
    }

    private ResponseEntity<StreamingResponseBody> stream(MockerMonitoringContext context, MockCompletionPlan plan, MockProtocolRenderer renderer) {
        StreamingResponseBody body = outputStream -> {
            monitoringService.virtualTaskStarted();
            boolean recorded = false;
            try {
                MockerStreamResult streamResult = streamWriter.write(outputStream, plan, renderer);
                monitoringService.recordCompletion(context, plan, streamResult.success(), streamResult.interrupted());
                recorded = true;
            } catch (Exception e) {
                if (!recorded) {
                    monitoringService.recordCompletion(context, plan, false, true);
                }
            } finally {
                monitoringService.virtualTaskFinished();
            }
        };
        return ResponseEntity.ok()
                .contentType(MediaType.TEXT_EVENT_STREAM)
                .cacheControl(CacheControl.noCache())
                .header("X-Accel-Buffering", "no")
                .body(body);
    }

    private ResponseEntity<StreamingResponseBody> json(HttpStatus status, JSONObject payload) {
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_JSON)
                .body(outputStream -> writeJson(outputStream, payload));
    }

    private void writeJson(java.io.OutputStream outputStream, JSONObject payload) throws java.io.IOException {
        outputStream.write(JSON.toJSONBytes(payload));
        outputStream.flush();
    }

    private boolean streamRequested(String requestBodyText) {
        if (requestBodyText == null || requestBodyText.isBlank()) {
            return false;
        }
        try {
            return JSON.parseObject(requestBodyText).getBooleanValue("stream");
        } catch (Exception ignored) {
            return false;
        }
    }

    private boolean taskCreateRequested(MockerProtocol protocol, HttpServletRequest request) {
        if (!"POST".equalsIgnoreCase(request.getMethod())) {
            return false;
        }
        if (protocol.taskBased()) {
            return true;
        }
        return protocol == MockerProtocol.ALI_IMAGE_GENERATIONS && request.getRequestURI().contains("/api/v1/services/");
    }

    private boolean taskQueryRequested(MockerProtocol protocol, HttpServletRequest request) {
        return "GET".equalsIgnoreCase(request.getMethod()) && protocol.supportsTaskQuery();
    }

    private String taskIdFromPath(HttpServletRequest request) {
        String uri = request.getRequestURI();
        int slashIndex = uri.lastIndexOf('/');
        if (slashIndex < 0 || slashIndex == uri.length() - 1) {
            return "";
        }
        return uri.substring(slashIndex + 1);
    }

    private JSONObject errorPayload(MockerProtocol protocol, String message) {
        if (taskRendererRegistry.supports(protocol)) {
            return taskRendererRegistry.get(protocol).error(message);
        }
        return rendererRegistry.get(protocol).error(message);
    }

    private Long elapsedMs(Instant startedAt) {
        return java.time.Duration.between(startedAt, Instant.now()).toMillis();
    }
}

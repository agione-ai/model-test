package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.fixture.ExpandedFixture;
import com.prophetech.benchmark.mocker.fixture.FeatureFixture;
import com.prophetech.benchmark.mocker.fixture.FixtureWire;
import com.prophetech.benchmark.mocker.fixture.HeaderFixture;
import com.prophetech.benchmark.mocker.fixture.ToolFixtureContract;
import com.prophetech.benchmark.mocker.fixture.ToolFixtureEvidence;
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
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.time.Instant;
import java.util.Locale;
import java.util.concurrent.ExecutorService;

@Service
public class ModelMockerRuntimeService {
    private static final String GENERIC_AUTH_FAILURE = "Invalid model mocker access key.";
    private static final String GENERIC_RUNTIME_FAILURE = "Model mocker interrupted the response.";
    public static final String HEADER_SERVER_TIMING = "Server-Timing";
    public static final String HEADER_MOCKER_CODE = "X-Mocker-Code";
    public static final String HEADER_MOCKER_PLAN_MS = "X-Mocker-Plan-Ms";
    public static final String HEADER_MOCKER_PLANNED_FIRST_MS = "X-Mocker-Planned-First-Ms";
    public static final String HEADER_MOCKER_PLANNED_TOTAL_MS = "X-Mocker-Planned-Total-Ms";
    public static final String HEADER_MOCKER_CHUNK_COUNT = "X-Mocker-Chunk-Count";

    private final ModelMockerService mockerService;
    private final MockCompletionPlanner planner;
    private final MockProtocolRendererRegistry rendererRegistry;
    private final MockTaskProtocolRendererRegistry taskRendererRegistry;
    private final MockerAccessKeyValidator accessKeyValidator;
    private final SseStreamWriter streamWriter;
    private final MockerMediaTaskStore taskStore;
    private final MockerMonitoringService monitoringService;
    private final ExecutorService mockerVirtualExecutor;
    private final FeatureFixture featureFixture = new FeatureFixture();
    @Value("${MODEL_TESTER_TOOL_FIXTURE_ENABLED:false}")
    private boolean toolFixtureEnabled;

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
        long receivedNanos = System.nanoTime();
        ModelMockerConfig config = mockerService.requireEnabledConfig(mockerCode);
        if (!accessKeyValidator.validate(config, request)) {
            MockerMonitoringContext context = monitoringService.begin(config, request, streamRequested(requestBodyText));
            monitoringService.recordAuthFailure(context);
            return json(HttpStatus.UNAUTHORIZED, errorPayload(config.protocol(), GENERIC_AUTH_FAILURE));
        }

        if (taskQueryRequested(config.protocol(), request)) {
            return queryTask(config, request, receivedNanos);
        }
        if ("GET".equalsIgnoreCase(request.getMethod())) {
            return json(HttpStatus.METHOD_NOT_ALLOWED, errorPayload(config.protocol(), "GET is only supported for task query endpoints."));
        }
        if (taskCreateRequested(config.protocol(), request)) {
            return createTask(config, requestBodyText, request, receivedNanos);
        }

        MockProtocolRenderer renderer = rendererRegistry.get(config.protocol());
        if (ToolFixtureContract.reserved(config.code())) {
            return fixture(config, requestBodyText, request, renderer, receivedNanos);
        }
        return render(config, request, renderer, planner.plan(config, requestBodyText), receivedNanos);
    }

    private ResponseEntity<StreamingResponseBody> fixture(ModelMockerConfig config, String text,
            HttpServletRequest request, MockProtocolRenderer renderer, long receivedNanos) {
        boolean chinese = "zh".equals(request.getLocale().getLanguage());
        if (!toolFixtureEnabled || !ToolFixtureContract.matches(config.code(), config.protocol())
                || !ToolFixtureContract.acceptsPath(config.code(), config.protocol(), request.getRequestURI())) {
            return json(HttpStatus.NOT_FOUND, renderer.error(chinese ? "工具验证夹具未启用。" : "Tool contract fixture is not enabled."));
        }
        JSONObject body = null;
        if (text != null && text.length() <= ToolFixtureContract.MAX_BODY_BYTES) {
            try {
                body = JSON.parseObject(text);
            } catch (RuntimeException ignored) {
                // 畸形请求不进入证据日志。
            }
        }
        if (body == null) {
            return json(HttpStatus.BAD_REQUEST, renderer.error(chinese ? "夹具请求必须是限长的 JSON 对象。"
                    : "The fixture requires a JSON object within the size limit."));
        }
        var header = HeaderFixture.parse(config.protocol(), body);
        if (header != null) {
            return renderHeaderFixture(config, body, request, renderer, header, chinese, receivedNanos);
        }
        var expanded = ExpandedFixture.parse(config.protocol(), body);
        if (expanded != null) {
            expanded.record(config.code());
            if (expanded.errorParam() != null) {
                var error = renderer.error(chinese ? "合成协议契约拒绝参数。" : "The synthetic protocol contract rejected a parameter.");
                error.getJSONObject("error").putAll(expanded.errorDetails(config.protocol(), chinese));
                return json(HttpStatus.BAD_REQUEST, error);
            }
            var wire = expanded.wire(config.protocol(), config.model());
            if (wire != null) return renderFixtureWire(wire, body.getBooleanValue("stream"));
            return render(config, request, renderer, planner.planExpanded(config, body, expanded), receivedNanos);
        }
        var feature = featureFixture.evaluate(config.protocol(), body);
        if (feature != null) {
            return renderFeature(config, body, request, renderer, feature, chinese, receivedNanos);
        }
        var decision = ToolFixtureContract.evaluate(config.protocol(), body);
        ToolFixtureEvidence.record(config.code(), request.getHeader("anthropic-version"), body, decision);
        if (!decision.accepted()) {
            JSONObject error = renderer.error(chinese ? "请求与合成工具契约不匹配。" : "The request does not match the synthetic tool contract.");
            JSONObject detail = error.getJSONObject("error");
            if (decision.profile() == ToolFixtureContract.ErrorProfile.LEGACY) {
                detail.put("code", decision.outcome());
            } else {
                detail.put("type", "invalid_request_error");
                if (config.protocol() != MockerProtocol.ANTHROPIC_MESSAGES) {
                    detail.put("code", "invalid_value");
                }
                // Anthropic 的 param 是本实验的结构化扩展，不宣称属于其标准 error envelope。
                if (decision.profile() == ToolFixtureContract.ErrorProfile.PARAMETER) {
                    detail.put("param", decision.param());
                }
            }
            return json(HttpStatus.BAD_REQUEST, error);
        }
        return render(config, request, renderer, planner.planFixture(config, body, decision), receivedNanos);
    }

    private ResponseEntity<StreamingResponseBody> renderFixtureWire(FixtureWire wire, boolean sse) {
        if (!sse) return json(HttpStatus.OK, wire.body());
        var formatter = new SseFrameFormatter();
        // 专用夹具写出有限个固定协议事件，不创建异步后台资源。
        return ResponseEntity.ok().contentType(MediaType.TEXT_EVENT_STREAM).cacheControl(CacheControl.noCache())
                .body(output -> {
                    for (var frame : wire.events()) {
                        output.write(formatter.format(frame));
                        output.flush();
                    }
                });
    }

    private ResponseEntity<StreamingResponseBody> renderHeaderFixture(ModelMockerConfig config, JSONObject body,
            HttpServletRequest request, MockProtocolRenderer renderer, HeaderFixture fixture,
            boolean chinese, long receivedNanos) {
        fixture.record(config.code(), request, config.accessKeys());
        var headers = fixture.responseHeaders(config.protocol());
        if (fixture.status().isError()) {
            var error = renderer.error(chinese ? "合成请求头验证错误。" : "Synthetic header contract error.");
            error.getJSONObject("error").putAll(fixture.errorDetails(config.protocol(), chinese));
            return jsonBytes(fixture.status(), JSON.toJSONBytes(error), headers);
        }
        var plan = planner.planHeaderFixture(config, body, "header-ok:" + fixture.nonce());
        var rendered = render(config, request, renderer, plan, receivedNanos);
        return ResponseEntity.status(rendered.getStatusCode()).headers(rendered.getHeaders())
                .headers(headers).body(rendered.getBody());
    }

    private ResponseEntity<StreamingResponseBody> renderFeature(ModelMockerConfig config, JSONObject body,
            HttpServletRequest request, MockProtocolRenderer renderer, FeatureFixture.Decision feature,
            boolean chinese, long receivedNanos) {
        featureFixture.record(config.code(), request.getHeader("anthropic-version"), feature);
        if (!feature.accepted()) {
            JSONObject error = renderer.error(chinese ? "请求与合成功能契约不匹配。"
                    : "The request does not match the synthetic feature contract.");
            JSONObject detail = error.getJSONObject("error");
            detail.put("type", "invalid_request_error");
            if (config.protocol() != MockerProtocol.ANTHROPIC_MESSAGES) detail.put("code", "invalid_value");
            detail.put("param", feature.errorParam());
            return json(HttpStatus.BAD_REQUEST, error);
        }
        MockCompletionPlan plan = planner.planFeature(config, body, feature);
        if (!plan.firstTokenError() && !plan.completionError()) featureFixture.remember(feature, "resp_" + plan.id());
        return render(config, request, renderer, plan, receivedNanos);
    }
    private ResponseEntity<StreamingResponseBody> render(ModelMockerConfig config, HttpServletRequest request,
            MockProtocolRenderer renderer, MockCompletionPlan plan, long receivedNanos) {
        long plannedNanos = System.nanoTime();
        MockerMonitoringContext context = monitoringService.begin(config, request, plan.stream());
        if (plan.stream()) {
            return stream(context, plan, renderer, receivedNanos, plannedNanos);
        }
        return nonStream(context, plan, renderer, receivedNanos, plannedNanos);
    }

    private ResponseEntity<StreamingResponseBody> createTask(
            ModelMockerConfig config,
            String requestBodyText,
            HttpServletRequest request,
            long receivedNanos
    ) {
        MockTaskProtocolRenderer renderer = taskRendererRegistry.get(config.protocol());
        MockCompletionPlan plan = planner.plan(config, requestBodyText);
        long plannedNanos = System.nanoTime();
        MockerMonitoringContext context = monitoringService.begin(config, request, false);
        MockerMediaTask task = taskStore.create(config, plan, context);
        byte[] payloadBytes = JSON.toJSONBytes(renderer.create(task));
        HttpHeaders headers = timingHeaders(config.code(), plan, receivedNanos, plannedNanos, System.nanoTime());
        return jsonBytes(HttpStatus.OK, payloadBytes, headers);
    }

    private ResponseEntity<StreamingResponseBody> queryTask(
            ModelMockerConfig config,
            HttpServletRequest request,
            long receivedNanos
    ) {
        MockTaskProtocolRenderer renderer = taskRendererRegistry.get(config.protocol());
        MockerMonitoringContext context = monitoringService.begin(config, request, false);
        Instant startedAt = Instant.now();
        String taskId = taskIdFromPath(request);
        ResponseEntity<StreamingResponseBody> response = taskStore.find(config.code(), taskId)
                .map(task -> {
                    monitoringService.recordCompletion(context, new TokenUsage(0, 0, 0), true, false, null, elapsedMs(startedAt));
                    byte[] payloadBytes = JSON.toJSONBytes(renderer.query(task));
                    HttpHeaders headers = taskQueryTimingHeaders(config.code(), receivedNanos, System.nanoTime());
                    return jsonBytes(HttpStatus.OK, payloadBytes, headers);
                })
                .orElseGet(() -> {
                    monitoringService.recordCompletion(context, new TokenUsage(0, 0, 0), false, false, null, elapsedMs(startedAt));
                    byte[] payloadBytes = JSON.toJSONBytes(renderer.notFound(taskId));
                    HttpHeaders headers = taskQueryTimingHeaders(config.code(), receivedNanos, System.nanoTime());
                    return jsonBytes(HttpStatus.NOT_FOUND, payloadBytes, headers);
                });
        return response;
    }

    private ResponseEntity<StreamingResponseBody> nonStream(
            MockerMonitoringContext context,
            MockCompletionPlan plan,
            MockProtocolRenderer renderer,
            long receivedNanos,
            long plannedNanos
    ) {
        boolean interrupted = plan.firstTokenError() || plan.completionError();
        HttpStatus status = interrupted ? HttpStatus.INTERNAL_SERVER_ERROR : HttpStatus.OK;
        if (plan.completionDelayMs() <= 0) {
            // 0ms 静态基准场景预先序列化，避免 Thread.sleep(0) 调度抖动并在 Server-Timing 中精确体现服务端总开销。
            JSONObject payload = interrupted ? renderer.error(GENERIC_RUNTIME_FAILURE) : renderer.nonStream(plan);
            byte[] payloadBytes = JSON.toJSONBytes(payload);
            HttpHeaders headers = timingHeaders(plan.config().code(), plan, receivedNanos, plannedNanos, System.nanoTime());
            StreamingResponseBody body = outputStream -> {
                monitoringService.virtualTaskStarted();
                try {
                    outputStream.write(payloadBytes);
                    outputStream.flush();
                    monitoringService.recordCompletion(context, plan, !interrupted, interrupted);
                } finally {
                    monitoringService.virtualTaskFinished();
                }
            };
            return ResponseEntity.status(status)
                    .headers(headers)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body);
        }
        HttpHeaders headers = timingHeaders(plan.config().code(), plan, receivedNanos, plannedNanos, null);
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
                .headers(headers)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body);
    }

    private ResponseEntity<StreamingResponseBody> stream(
            MockerMonitoringContext context,
            MockCompletionPlan plan,
            MockProtocolRenderer renderer,
            long receivedNanos,
            long plannedNanos
    ) {
        HttpHeaders headers = timingHeaders(plan.config().code(), plan, receivedNanos, plannedNanos, null);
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
                .headers(headers)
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

    private ResponseEntity<StreamingResponseBody> jsonBytes(HttpStatus status, byte[] payloadBytes, HttpHeaders headers) {
        return ResponseEntity.status(status)
                .headers(headers)
                .contentType(MediaType.APPLICATION_JSON)
                .body(outputStream -> {
                    outputStream.write(payloadBytes);
                    outputStream.flush();
                });
    }

    private HttpHeaders timingHeaders(
            String mockerCode,
            MockCompletionPlan plan,
            long receivedNanos,
            long plannedNanos,
            Long renderedNanos
    ) {
        HttpHeaders headers = new HttpHeaders();
        double planMs = nanosToMs(plannedNanos - receivedNanos);
        StringBuilder timing = new StringBuilder();
        timing.append("mocker_plan;dur=").append(formatMs(planMs));
        if (renderedNanos != null) {
            double renderMs = nanosToMs(renderedNanos - plannedNanos);
            double totalMs = nanosToMs(renderedNanos - receivedNanos);
            timing.append(", mocker_render;dur=").append(formatMs(renderMs));
            timing.append(", mocker_total;dur=").append(formatMs(totalMs));
        }
        headers.set(HEADER_SERVER_TIMING, timing.toString());
        headers.set(HEADER_MOCKER_CODE, mockerCode);
        headers.set(HEADER_MOCKER_PLAN_MS, formatMs(planMs));
        headers.set(HEADER_MOCKER_PLANNED_FIRST_MS, String.valueOf(plan.firstTokenDelayMs()));
        headers.set(HEADER_MOCKER_PLANNED_TOTAL_MS, String.valueOf(plan.completionDelayMs()));
        headers.set(HEADER_MOCKER_CHUNK_COUNT, String.valueOf(plan.contentChunkCount()));
        return headers;
    }

    private HttpHeaders taskQueryTimingHeaders(String mockerCode, long receivedNanos, long finishedNanos) {
        HttpHeaders headers = new HttpHeaders();
        double totalMs = nanosToMs(finishedNanos - receivedNanos);
        headers.set(HEADER_SERVER_TIMING, "mocker_total;dur=" + formatMs(totalMs));
        headers.set(HEADER_MOCKER_CODE, mockerCode);
        headers.set(HEADER_MOCKER_PLAN_MS, formatMs(totalMs));
        return headers;
    }

    private double nanosToMs(long nanos) {
        return Math.max(0L, nanos) / 1_000_000.0d;
    }

    private String formatMs(double ms) {
        return String.format(Locale.ROOT, "%.3f", ms);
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

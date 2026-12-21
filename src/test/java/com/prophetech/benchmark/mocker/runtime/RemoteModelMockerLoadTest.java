package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.alibaba.fastjson2.JSONWriter;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.*;

@EnabledIfSystemProperty(named = "remote.mocker.load.enabled", matches = "true")
class RemoteModelMockerLoadTest {
    private static final String DEFAULT_BASE_URL = "http://localhost:8081";
    private static final List<String> TARGET_CODES = List.of("0001", "0002", "0003");
    private static final long LOWER_TOLERANCE_MS = 500;
    private static final long FIRST_FRAME_UPPER_TOLERANCE_MS = 5_000;
    private static final long COMPLETION_UPPER_TOLERANCE_MS = 30_000;

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(10))
            .build();

    @Test
    void remoteMockersMatchConfiguredSseAndPerformance() throws Exception {
        String baseUrl = property("remote.mocker.base-url", DEFAULT_BASE_URL);
        int iterations = intProperty("remote.mocker.load.iterations", 1);
        int maxAttempts = intProperty("remote.mocker.load.max-attempts", 3);
        int timeoutSeconds = intProperty("remote.mocker.load.timeout-seconds", 180);

        List<RemoteMocker> mockers = loadMockers(baseUrl);
        List<LoadResult> results = runLoad(baseUrl, mockers, iterations, maxAttempts, timeoutSeconds);
        Path reportPath = writeReport(baseUrl, iterations, maxAttempts, results);
        System.out.println("Remote mocker load report: " + reportPath.toAbsolutePath());

        assertAll("remote mocker load results", resultAssertions(results));
    }

    private List<RemoteMocker> loadMockers(String baseUrl) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(baseUrl + "/api/mockers"))
                .timeout(Duration.ofSeconds(15))
                .GET()
                .build();
        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        assertTrue(response.statusCode() >= 200 && response.statusCode() < 300, "Unable to load remote mocker configs.");
        JSONObject root = JSON.parseObject(response.body());
        assertTrue(root.getBooleanValue("success"), "Remote mocker config API returned a failure response.");
        JSONArray data = root.getJSONArray("data");
        assertNotNull(data, "Remote mocker config API returned no data.");

        List<RemoteMocker> mockers = new ArrayList<>();
        for (Object item : data) {
            JSONObject config = (JSONObject) item;
            String code = config.getString("code");
            if (!TARGET_CODES.contains(code)) {
                continue;
            }
            String protocol = config.getString("protocol");
            mockers.add(new RemoteMocker(
                    code,
                    protocol,
                    config.getString("model"),
                    config.getString("requestBasePath") + protocolPath(protocol),
                    new Limits(config.getJSONArray("firstTokenLatency")),
                    new Limits(config.getJSONArray("completionLatency")),
                    new Limits(config.getJSONArray("outputTokens"))
            ));
        }
        mockers.sort(Comparator.comparing(RemoteMocker::code));
        assertTrue(mockers.size() == TARGET_CODES.size(), "Remote environment must expose all three model mockers.");
        return mockers;
    }

    private List<LoadResult> runLoad(String baseUrl, List<RemoteMocker> mockers, int iterations, int maxAttempts, int timeoutSeconds) throws Exception {
        List<Callable<LoadResult>> tasks = new ArrayList<>();
        for (RemoteMocker mocker : mockers) {
            for (int index = 1; index <= iterations; index += 1) {
                int iteration = index;
                tasks.add(() -> executeWithRetry(baseUrl, mocker, iteration, maxAttempts, timeoutSeconds));
            }
        }

        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<LoadResult>> futures = new ArrayList<>();
            for (Callable<LoadResult> task : tasks) {
                futures.add(executor.submit(task));
            }
            List<LoadResult> results = new ArrayList<>();
            for (Future<LoadResult> future : futures) {
                results.add(future.get());
            }
            return results.stream()
                    .sorted(Comparator.comparing((LoadResult result) -> result.mocker().code()).thenComparingInt(LoadResult::iteration))
                    .toList();
        }
    }

    private LoadResult executeWithRetry(String baseUrl, RemoteMocker mocker, int iteration, int maxAttempts, int timeoutSeconds) {
        LoadResult last = null;
        for (int attempt = 1; attempt <= maxAttempts; attempt += 1) {
            LoadResult result = execute(baseUrl, mocker, iteration, attempt, timeoutSeconds);
            if (result.success() && result.hasTerminalSignal()) {
                return result;
            }
            last = result;
        }
        return last;
    }

    private LoadResult execute(String baseUrl, RemoteMocker mocker, int iteration, int attempt, int timeoutSeconds) {
        Instant startedAt = Instant.now();
        long startedNanos = System.nanoTime();
        try {
            HttpRequest request = HttpRequest.newBuilder(URI.create(baseUrl + mocker.path()))
                    .timeout(Duration.ofSeconds(timeoutSeconds))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(requestBody(mocker), StandardCharsets.UTF_8))
                    .build();
            HttpResponse<InputStream> response = client.send(request, HttpResponse.BodyHandlers.ofInputStream());
            SseMetrics metrics = readSse(mocker, response.body(), startedNanos);
            return LoadResult.success(
                    mocker,
                    iteration,
                    attempt,
                    response.statusCode(),
                    contentType(response),
                    metrics.firstFrameLatencyMs(),
                    metrics.totalLatencyMs(),
                    metrics.outputTokens(),
                    metrics.frameCount(),
                    metrics.bodyBytes(),
                    metrics.terminalSignal(),
                    metrics.formatErrors(),
                    startedAt.toString()
            );
        } catch (Exception e) {
            return LoadResult.failure(mocker, iteration, attempt, startedAt.toString(), e.getClass().getSimpleName() + ": " + e.getMessage());
        }
    }

    private SseMetrics readSse(RemoteMocker mocker, InputStream inputStream, long startedNanos) throws Exception {
        long firstFrameAt = -1;
        long terminalAt = -1;
        int frameCount = 0;
        int outputTokens = -1;
        long bodyBytes = 0;
        String terminalSignal = null;
        List<String> formatErrors = new ArrayList<>();
        String eventName = null;
        StringBuilder dataBuilder = new StringBuilder();

        try (BufferedReader reader = new BufferedReader(new InputStreamReader(inputStream, StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                bodyBytes += line.getBytes(StandardCharsets.UTF_8).length + 1L;
                if (line.isEmpty()) {
                    if (!dataBuilder.isEmpty()) {
                        frameCount += 1;
                        if (firstFrameAt < 0) {
                            firstFrameAt = System.nanoTime();
                        }
                        FrameOutcome outcome = inspectFrame(mocker, eventName, dataBuilder.toString());
                        if (outcome.outputTokens() >= 0) {
                            outputTokens = outcome.outputTokens();
                        }
                        if (outcome.terminalSignal() != null) {
                            terminalSignal = outcome.terminalSignal();
                            terminalAt = System.nanoTime();
                            break;
                        }
                    }
                    eventName = null;
                    dataBuilder.setLength(0);
                    continue;
                }
                if (line.startsWith("data:")) {
                    if (!line.startsWith("data: ")) {
                        formatErrors.add("SSE data field must use 'data: ' prefix.");
                    }
                    if (!dataBuilder.isEmpty()) {
                        dataBuilder.append('\n');
                    }
                    dataBuilder.append(line.length() >= 6 ? line.substring(6) : "");
                    continue;
                }
                if (line.startsWith("event:")) {
                    if (!line.startsWith("event: ")) {
                        formatErrors.add("SSE event field must use 'event: ' prefix.");
                    }
                    eventName = line.length() >= 7 ? line.substring(7) : "";
                    continue;
                }
                if (!line.startsWith(":")) {
                    formatErrors.add("Unsupported SSE line: " + line);
                }
            }
        }

        long firstLatencyMs = firstFrameAt < 0 ? -1 : elapsedMs(startedNanos, firstFrameAt);
        long totalLatencyMs = terminalAt < 0 ? elapsedMs(startedNanos, System.nanoTime()) : elapsedMs(startedNanos, terminalAt);
        return new SseMetrics(firstLatencyMs, totalLatencyMs, outputTokens, frameCount, bodyBytes, terminalSignal, List.copyOf(formatErrors));
    }

    private FrameOutcome inspectFrame(RemoteMocker mocker, String eventName, String data) {
        if ("OPENAI_CHAT_COMPLETIONS".equals(mocker.protocol())) {
            return inspectOpenAiChat(data);
        }
        if ("OPENAI_RESPONSES".equals(mocker.protocol())) {
            return inspectOpenAiResponses(eventName, data);
        }
        return inspectAnthropic(eventName, data);
    }

    private FrameOutcome inspectOpenAiChat(String data) {
        if ("[DONE]".equals(data)) {
            return new FrameOutcome(-1, "[DONE]");
        }
        JSONObject json = JSON.parseObject(data);
        JSONObject usage = json.getJSONObject("usage");
        if (usage != null) {
            return new FrameOutcome(usage.getIntValue("completion_tokens"), null);
        }
        return FrameOutcome.empty();
    }

    private FrameOutcome inspectOpenAiResponses(String eventName, String data) {
        JSONObject json = JSON.parseObject(data);
        String type = json.getString("type");
        if ("response.completed".equals(eventName) || "response.completed".equals(type)) {
            JSONObject response = json.getJSONObject("response");
            JSONObject usage = response == null ? null : response.getJSONObject("usage");
            return new FrameOutcome(usage == null ? -1 : usage.getIntValue("output_tokens"), "response.completed");
        }
        return FrameOutcome.empty();
    }

    private FrameOutcome inspectAnthropic(String eventName, String data) {
        JSONObject json = JSON.parseObject(data);
        String type = json.getString("type");
        if ("message_delta".equals(eventName) || "message_delta".equals(type)) {
            JSONObject usage = json.getJSONObject("usage");
            return new FrameOutcome(usage == null ? -1 : usage.getIntValue("output_tokens"), null);
        }
        if ("message_stop".equals(eventName) || "message_stop".equals(type)) {
            return new FrameOutcome(-1, "message_stop");
        }
        return FrameOutcome.empty();
    }

    private Stream<org.junit.jupiter.api.function.Executable> resultAssertions(List<LoadResult> results) {
        return results.stream().map(result -> () -> assertResult(result));
    }

    private void assertResult(LoadResult result) {
        RemoteMocker mocker = result.mocker();
        assertTrue(result.success(), label(result, "request failed: " + result.errorMessage()));
        assertTrue(result.statusCode() >= 200 && result.statusCode() < 300, label(result, "unexpected HTTP status: " + result.statusCode()));
        assertTrue(result.contentType().contains("text/event-stream"), label(result, "response is not text/event-stream: " + result.contentType()));
        assertTrue(result.hasTerminalSignal(), label(result, "missing terminal SSE signal."));
        assertTrue(result.frameCount() > 0, label(result, "no SSE frames were received."));
        assertTrue(result.outputTokens() >= mocker.outputTokens().min() && result.outputTokens() <= mocker.outputTokens().max(),
                label(result, "output tokens outside configured range: " + result.outputTokens()));
        assertTrue(result.firstFrameLatencyMs() >= mocker.firstTokenLatency().min() - LOWER_TOLERANCE_MS,
                label(result, "first frame latency is lower than configured range: " + result.firstFrameLatencyMs()));
        assertTrue(result.firstFrameLatencyMs() <= mocker.firstTokenLatency().max() + FIRST_FRAME_UPPER_TOLERANCE_MS,
                label(result, "first frame latency exceeds configured range: " + result.firstFrameLatencyMs()));
        long minTotalMs = Math.min(mocker.firstTokenLatency().min(), mocker.completionLatency().min()) - LOWER_TOLERANCE_MS;
        long maxTotalMs = Math.max(mocker.firstTokenLatency().max(), mocker.completionLatency().max()) + COMPLETION_UPPER_TOLERANCE_MS;
        assertTrue(result.totalLatencyMs() >= Math.max(0, minTotalMs),
                label(result, "total latency is lower than configured range: " + result.totalLatencyMs()));
        assertTrue(result.totalLatencyMs() <= maxTotalMs,
                label(result, "total latency exceeds configured range: " + result.totalLatencyMs()));
        assertTrue(result.formatErrors().isEmpty(), label(result, "SSE format errors: " + result.formatErrors()));
    }

    private Path writeReport(String baseUrl, int iterations, int maxAttempts, List<LoadResult> results) throws Exception {
        Files.createDirectories(Path.of("target"));
        JSONObject root = new JSONObject();
        root.put("baseUrl", baseUrl);
        root.put("iterations", iterations);
        root.put("maxAttempts", maxAttempts);
        root.put("createdAt", Instant.now().toString());
        JSONArray items = new JSONArray();
        for (LoadResult result : results) {
            items.add(result.toJson());
        }
        root.put("results", items);
        Path path = Path.of("target", "remote-mocker-load-report.json");
        Files.writeString(path, JSON.toJSONString(root, JSONWriter.Feature.PrettyFormat), StandardCharsets.UTF_8);
        return path;
    }

    private String requestBody(RemoteMocker mocker) {
        if ("OPENAI_CHAT_COMPLETIONS".equals(mocker.protocol())) {
            return JSON.toJSONString(JSONObject.of(
                    "model", mocker.model(),
                    "stream", true,
                    "messages", JSONArray.of(JSONObject.of("role", "user", "content", "hello"))
            ));
        }
        if ("OPENAI_RESPONSES".equals(mocker.protocol())) {
            return JSON.toJSONString(JSONObject.of(
                    "model", mocker.model(),
                    "stream", true,
                    "input", "hello"
            ));
        }
        return JSON.toJSONString(JSONObject.of(
                "model", mocker.model(),
                "stream", true,
                "max_tokens", 1024,
                "messages", JSONArray.of(JSONObject.of("role", "user", "content", "hello"))
        ));
    }

    private String protocolPath(String protocol) {
        return switch (protocol) {
            case "OPENAI_CHAT_COMPLETIONS" -> "/v1/chat/completions";
            case "OPENAI_RESPONSES" -> "/v1/responses";
            case "ANTHROPIC_MESSAGES" -> "/v1/messages";
            default -> throw new IllegalArgumentException("Unsupported mocker protocol: " + protocol);
        };
    }

    private String contentType(HttpResponse<?> response) {
        return response.headers().firstValue("content-type").orElse("");
    }

    private String property(String name, String defaultValue) {
        String value = System.getProperty(name);
        return value == null || value.isBlank() ? defaultValue : value;
    }

    private int intProperty(String name, int defaultValue) {
        String value = System.getProperty(name);
        return value == null || value.isBlank() ? defaultValue : Integer.parseInt(value);
    }

    private long elapsedMs(long startedNanos, long endedNanos) {
        return Duration.ofNanos(endedNanos - startedNanos).toMillis();
    }

    private String label(LoadResult result, String message) {
        return result.mocker().code() + "#" + result.iteration() + "/attempt-" + result.attempt() + " " + message;
    }

    private record RemoteMocker(
            String code,
            String protocol,
            String model,
            String path,
            Limits firstTokenLatency,
            Limits completionLatency,
            Limits outputTokens
    ) {
    }

    private record Limits(long min, long max) {
        private Limits(JSONArray buckets) {
            this(
                    buckets.stream().map(JSONObject.class::cast).mapToLong(bucket -> bucket.getLongValue("min")).min().orElseThrow(),
                    buckets.stream().map(JSONObject.class::cast).mapToLong(bucket -> bucket.getLongValue("max")).max().orElseThrow()
            );
        }
    }

    private record SseMetrics(
            long firstFrameLatencyMs,
            long totalLatencyMs,
            int outputTokens,
            int frameCount,
            long bodyBytes,
            String terminalSignal,
            List<String> formatErrors
    ) {
    }

    private record FrameOutcome(int outputTokens, String terminalSignal) {
        private static FrameOutcome empty() {
            return new FrameOutcome(-1, null);
        }
    }

    private record LoadResult(
            RemoteMocker mocker,
            int iteration,
            int attempt,
            boolean success,
            int statusCode,
            String contentType,
            long firstFrameLatencyMs,
            long totalLatencyMs,
            int outputTokens,
            int frameCount,
            long bodyBytes,
            String terminalSignal,
            List<String> formatErrors,
            String startedAt,
            String errorMessage
    ) {
        private static LoadResult success(
                RemoteMocker mocker,
                int iteration,
                int attempt,
                int statusCode,
                String contentType,
                long firstFrameLatencyMs,
                long totalLatencyMs,
                int outputTokens,
                int frameCount,
                long bodyBytes,
                String terminalSignal,
                List<String> formatErrors,
                String startedAt
        ) {
            return new LoadResult(mocker, iteration, attempt, true, statusCode, contentType, firstFrameLatencyMs, totalLatencyMs,
                    outputTokens, frameCount, bodyBytes, terminalSignal, formatErrors, startedAt, null);
        }

        private static LoadResult failure(RemoteMocker mocker, int iteration, int attempt, String startedAt, String errorMessage) {
            return new LoadResult(mocker, iteration, attempt, false, 0, "", -1, -1, -1, 0, 0, null, List.of(), startedAt, errorMessage);
        }

        private boolean hasTerminalSignal() {
            return terminalSignal != null && !terminalSignal.isBlank();
        }

        private JSONObject toJson() {
            JSONObject root = new JSONObject(new LinkedHashMap<>());
            root.put("code", mocker.code());
            root.put("protocol", mocker.protocol());
            root.put("model", mocker.model());
            root.put("iteration", iteration);
            root.put("attempt", attempt);
            root.put("success", success);
            root.put("statusCode", statusCode);
            root.put("contentType", contentType);
            root.put("firstFrameLatencyMs", firstFrameLatencyMs);
            root.put("totalLatencyMs", totalLatencyMs);
            root.put("outputTokens", outputTokens);
            root.put("frameCount", frameCount);
            root.put("bodyBytes", bodyBytes);
            root.put("terminalSignal", terminalSignal);
            root.put("formatErrors", formatErrors);
            root.put("startedAt", startedAt);
            root.put("errorMessage", errorMessage);
            root.put("configuredFirstTokenLatency", Map.of("min", mocker.firstTokenLatency().min(), "max", mocker.firstTokenLatency().max()));
            root.put("configuredCompletionLatency", Map.of("min", mocker.completionLatency().min(), "max", mocker.completionLatency().max()));
            return root;
        }
    }
}

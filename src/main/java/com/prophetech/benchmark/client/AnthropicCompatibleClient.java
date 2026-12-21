package com.prophetech.benchmark.client;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.config.BenchmarkConfig;
import com.prophetech.benchmark.config.BenchmarkConfig.EndpointConfig;
import com.prophetech.benchmark.model.RequestMetrics;
import okhttp3.*;
import okhttp3.sse.EventSource;
import okhttp3.sse.EventSourceListener;
import okhttp3.sse.EventSources;

import java.io.Closeable;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public class AnthropicCompatibleClient implements Closeable {

    private static final MediaType JSON_MEDIA_TYPE = MediaType.get("application/json");
    private static final String ANTHROPIC_PROTOCOL = "ANTHROPIC_MESSAGES";
    private static final String OPENAI_PROTOCOL = "OPENAI_CHAT_COMPLETIONS";
    private static final String OPENAI_RESPONSES_PROTOCOL = "OPENAI_RESPONSES";
    private static final String AUTHORIZATION_MODE = "AUTHORIZATION";
    private static final String X_API_KEY_MODE = "X_API_KEY";
    private static final int RAW_OUTPUT_LIMIT = 32_768;
    private static final int RAW_PREVIEW_LIMIT = 2_000;
    private static final int PROTOCOL_OUTPUT_LIMIT = 65_536;
    private static final int PROTOCOL_PREVIEW_LIMIT = 4_000;
    private static final long PROGRESS_EMIT_INTERVAL_MS = 200;

    private final EndpointConfig endpointConfig;
    private final OkHttpClient httpClient;
    private final TimingEventListener.Factory timingFactory;

    private AnthropicCompatibleClient(
            EndpointConfig endpointConfig,
            OkHttpClient httpClient,
            TimingEventListener.Factory timingFactory
    ) {
        this.endpointConfig = endpointConfig;
        this.httpClient = httpClient;
        this.timingFactory = timingFactory;
    }

    public static AnthropicCompatibleClient forEndpoint(EndpointConfig endpointConfig, BenchmarkConfig.Defaults config, boolean sharedConnectionPool) {
        TimingEventListener.Factory timingFactory = new TimingEventListener.Factory();
        OkHttpClient httpClient = new OkHttpClient.Builder()
                .connectTimeout(config.connectTimeout())
                .readTimeout(config.readTimeout())
                .writeTimeout(config.writeTimeout())
                .retryOnConnectionFailure(false)
                .connectionPool(sharedConnectionPool ? new ConnectionPool() : new ConnectionPool(0, 1, TimeUnit.MILLISECONDS))
                .eventListenerFactory(timingFactory)
                .build();
        return new AnthropicCompatibleClient(endpointConfig, httpClient, timingFactory);
    }

    private static long millisBetween(Instant start, Instant end) {
        return Duration.between(start, end).toMillis();
    }

    private static String protocolOf(EndpointConfig endpointConfig) {
        return endpointConfig.protocol() == null || endpointConfig.protocol().isBlank() ? ANTHROPIC_PROTOCOL : endpointConfig.protocol();
    }

    private static String defaultPath(String protocol) {
        if (OPENAI_PROTOCOL.equals(protocol)) {
            return "/v1/chat/completions";
        }
        if (OPENAI_RESPONSES_PROTOCOL.equals(protocol)) {
            return "/v1/responses";
        }
        return "/v1/messages";
    }

    private static byte[] buildPayload(BenchmarkConfig.Defaults config, EndpointConfig endpointConfig) {
        if (endpointConfig.requestBody() != null && !endpointConfig.requestBody().isBlank()) {
            JSONObject requestBody = JSON.parseObject(endpointConfig.requestBody());
            String protocol = protocolOf(endpointConfig);
            if (OPENAI_PROTOCOL.equals(protocol)) {
                applyPromptOverride(requestBody, config.prompt());
                harmonizeOpenAiTokenFields(requestBody, config.maxTokens());
            } else if (OPENAI_RESPONSES_PROTOCOL.equals(protocol)) {
                applyResponsesPromptOverride(requestBody, config.prompt());
                harmonizeResponsesTokenFields(requestBody, config.maxTokens());
            } else {
                applyPromptOverride(requestBody, config.prompt());
                if (!requestBody.containsKey("max_tokens")) {
                    requestBody.put("max_tokens", config.maxTokens());
                }
            }
            if (!requestBody.containsKey("model") || requestBody.getString("model") == null || requestBody.getString("model").isBlank()) {
                requestBody.put("model", endpointConfig.model());
            }
            if (!requestBody.containsKey("stream")) {
                requestBody.put("stream", true);
            }
            return JSON.toJSONString(requestBody).getBytes(StandardCharsets.UTF_8);
        }

        JSONObject root = new JSONObject();
        root.put("model", endpointConfig.model());
        root.put("stream", true);
        String protocol = protocolOf(endpointConfig);
        if (OPENAI_RESPONSES_PROTOCOL.equals(protocol)) {
            root.put("input", new Object[]{Map.of("role", "user", "content", new Object[]{Map.of("type", "input_text", "text", config.prompt())})});
            root.put("max_output_tokens", config.maxTokens());
        } else if (OPENAI_PROTOCOL.equals(protocol)) {
            root.put("messages", new Object[]{Map.of("role", "user", "content", config.prompt())});
            root.put("max_tokens", config.maxTokens());
            root.put("max_completion_tokens", config.maxTokens());
        } else {
            root.put("messages", new Object[]{Map.of("role", "user", "content", config.prompt())});
            root.put("max_tokens", config.maxTokens());
        }
        return JSON.toJSONString(root).getBytes(StandardCharsets.UTF_8);
    }

    private static void applyPromptOverride(JSONObject requestBody, String prompt) {
        if (prompt == null || prompt.isBlank()) {
            return;
        }
        JSONArray messages = requestBody.getJSONArray("messages");
        if (messages == null || messages.isEmpty()) {
            requestBody.put("messages", new Object[]{Map.of("role", "user", "content", prompt)});
            return;
        }

        for (int i = 0; i < messages.size(); i += 1) {
            JSONObject message = messages.getJSONObject(i);
            if (message == null || !"user".equalsIgnoreCase(message.getString("role"))) {
                continue;
            }
            Object content = message.get("content");
            if (content instanceof JSONArray contentBlocks) {
                boolean replaced = false;
                for (int j = 0; j < contentBlocks.size(); j += 1) {
                    JSONObject block = contentBlocks.getJSONObject(j);
                    if (block != null && "text".equalsIgnoreCase(block.getString("type"))) {
                        block.put("text", prompt);
                        replaced = true;
                        break;
                    }
                }
                if (!replaced) {
                    contentBlocks.add(JSONObject.of("type", "text", "text", prompt));
                }
                message.put("content", contentBlocks);
            } else {
                message.put("content", prompt);
            }
            return;
        }

        messages.add(JSONObject.of("role", "user", "content", prompt));
    }

    private static void harmonizeOpenAiTokenFields(JSONObject requestBody, int fallbackMaxTokens) {
        Integer maxTokens = requestBody.getInteger("max_tokens");
        Integer maxCompletionTokens = requestBody.getInteger("max_completion_tokens");
        if (maxTokens == null && maxCompletionTokens == null) {
            requestBody.put("max_tokens", fallbackMaxTokens);
            requestBody.put("max_completion_tokens", fallbackMaxTokens);
        } else if (maxTokens == null) {
            requestBody.put("max_tokens", maxCompletionTokens);
        } else if (maxCompletionTokens == null) {
            requestBody.put("max_completion_tokens", maxTokens);
        }
    }

    private static void applyResponsesPromptOverride(JSONObject requestBody, String prompt) {
        if (prompt == null || prompt.isBlank()) {
            return;
        }
        Object input = requestBody.get("input");
        if (input instanceof JSONArray items && !items.isEmpty()) {
            JSONObject first = items.getJSONObject(0);
            if (first != null) {
                first.put("content", new Object[]{Map.of("type", "input_text", "text", prompt)});
                return;
            }
        }
        requestBody.put("input", prompt);
    }

    private static void harmonizeResponsesTokenFields(JSONObject requestBody, int fallbackMaxTokens) {
        if (!requestBody.containsKey("max_output_tokens")) {
            requestBody.put("max_output_tokens", fallbackMaxTokens);
        }
    }

    private static String normalizeBaseUrl(String baseUrl) {
        if (baseUrl.endsWith("/")) {
            return baseUrl.substring(0, baseUrl.length() - 1);
        }
        return baseUrl;
    }

    private static String buildUrl(EndpointConfig endpointConfig) {
        String path = endpointConfig.requestPath() == null || endpointConfig.requestPath().isBlank()
                ? defaultPath(protocolOf(endpointConfig))
                : endpointConfig.requestPath().trim();
        if (path.startsWith("http://") || path.startsWith("https://")) {
            return path;
        }
        if (!path.startsWith("/")) {
            path = "/" + path;
        }
        return normalizeBaseUrl(endpointConfig.baseUrl()) + path;
    }

    private static String authModeOf(EndpointConfig endpointConfig) {
        return endpointConfig.authMode() == null || endpointConfig.authMode().isBlank()
                ? AUTHORIZATION_MODE
                : endpointConfig.authMode().trim().toUpperCase();
    }

    private static Headers buildHeaders(EndpointConfig endpointConfig) {
        Map<String, String> values = new HashMap<>();
        values.put("content-type", "application/json");
        values.put("accept", "text/event-stream");
        if (endpointConfig.requestHeaders() != null && !endpointConfig.requestHeaders().isBlank()) {
            JSONObject customHeaders = JSON.parseObject(endpointConfig.requestHeaders());
            for (String key : customHeaders.keySet()) {
                String normalizedKey = key.toLowerCase();
                if ("host".equals(normalizedKey) || "content-length".equals(normalizedKey)) {
                    continue;
                }
                values.put(key, String.valueOf(customHeaders.get(key)));
            }
        }
        removeHeaderIgnoreCase(values, "authorization");
        removeHeaderIgnoreCase(values, "x-api-key");
        if (X_API_KEY_MODE.equals(authModeOf(endpointConfig))) {
            values.put("x-api-key", endpointConfig.apiKey());
        } else {
            values.put("Authorization", "Bearer " + endpointConfig.apiKey());
        }
        if (ANTHROPIC_PROTOCOL.equals(protocolOf(endpointConfig))) {
            values.put("anthropic-version", "2023-06-01");
        }
        return Headers.of(values);
    }

    private static void removeHeaderIgnoreCase(Map<String, String> values, String headerName) {
        Iterator<String> iterator = values.keySet().iterator();
        while (iterator.hasNext()) {
            if (iterator.next().equalsIgnoreCase(headerName)) {
                iterator.remove();
            }
        }
    }

    private static String headersToJson(Headers headers) {
        JSONObject json = new JSONObject();
        for (String name : headers.names()) {
            String normalized = name.toLowerCase();
            if ("authorization".equals(normalized) || "x-api-key".equals(normalized) || "api-key".equals(normalized)) {
                json.put(name, "****");
            } else {
                json.put(name, headers.get(name));
            }
        }
        return JSON.toJSONString(json);
    }

    private static String sanitizedRequestBody(byte[] payloadBytes) {
        return new String(payloadBytes, StandardCharsets.UTF_8);
    }

    private static String formatSseFrame(String id, String type, String data) {
        StringBuilder frame = new StringBuilder();
        if (id != null && !id.isBlank()) {
            frame.append("id: ").append(id).append('\n');
        }
        if (type != null && !type.isBlank()) {
            frame.append("event: ").append(type).append('\n');
        }
        String payload = data == null ? "" : data;
        String[] lines = payload.split("\\R", -1);
        for (String line : lines) {
            frame.append("data: ").append(line).append('\n');
        }
        frame.append('\n');
        return frame.toString();
    }

    private static void appendProtocolFrame(StringBuilder protocolOutput, String frame) {
        if (protocolOutput.length() >= PROTOCOL_OUTPUT_LIMIT) {
            return;
        }
        int remaining = PROTOCOL_OUTPUT_LIMIT - protocolOutput.length();
        if (frame.length() <= remaining) {
            protocolOutput.append(frame);
        } else {
            protocolOutput.append(frame, 0, remaining);
        }
    }

    private static void appendRawOutput(StringBuilder rawOutput, String text) {
        if (rawOutput.length() >= RAW_OUTPUT_LIMIT) {
            return;
        }
        int remaining = RAW_OUTPUT_LIMIT - rawOutput.length();
        if (text.length() <= remaining) {
            rawOutput.append(text);
        } else {
            rawOutput.append(text, 0, remaining);
        }
    }

    private static OutputPayload toOutputPayload(String rawOutput) {
        String normalized = rawOutput == null ? "" : rawOutput;
        boolean truncated = normalized.length() > RAW_OUTPUT_LIMIT;
        String stored = trim(normalized, RAW_OUTPUT_LIMIT);
        return new OutputPayload(stored, trim(stored, RAW_PREVIEW_LIMIT), truncated, guessFormatHint(stored));
    }

    private static OutputPayload toProtocolPayload(String protocolOutput) {
        String normalized = protocolOutput == null ? "" : protocolOutput;
        boolean truncated = normalized.length() > PROTOCOL_OUTPUT_LIMIT;
        String stored = trim(normalized, PROTOCOL_OUTPUT_LIMIT);
        return new OutputPayload(stored, trim(stored, PROTOCOL_PREVIEW_LIMIT), truncated, guessProtocolFormatHint(stored));
    }

    private static String guessFormatHint(String value) {
        String trimmed = value == null ? "" : value.trim();
        if ((trimmed.startsWith("{") && trimmed.endsWith("}")) || (trimmed.startsWith("[") && trimmed.endsWith("]"))) {
            return "json";
        }
        return "text";
    }

    private static String guessProtocolFormatHint(String value) {
        String trimmed = value == null ? "" : value.trim();
        if (trimmed.contains("event:") || trimmed.contains("data:")) {
            return "sse";
        }
        if ((trimmed.startsWith("{") && trimmed.endsWith("}")) || (trimmed.startsWith("[") && trimmed.endsWith("]"))) {
            return "json";
        }
        return "text";
    }

    private static String trim(String value, int limit) {
        if (value == null || value.length() <= limit) {
            return value;
        }
        return value.substring(0, limit);
    }

    private static String extractErrorBody(Response response) {
        if (response == null || response.body() == null) {
            return null;
        }
        try (ResponseBody body = response.body()) {
            return body.string();
        } catch (Exception e) {
            return null;
        }
    }

    public RequestMetrics execute(String scenario, int requestIndex, BenchmarkConfig.Defaults config) {
        return execute(scenario, requestIndex, config, null);
    }

    public RequestMetrics execute(String scenario, int requestIndex, BenchmarkConfig.Defaults config, RequestProgressListener progressListener) {
        Instant requestStart = Instant.now();
        CompletableFuture<RequestMetrics> future = new CompletableFuture<>();
        Instant[] firstEventAt = new Instant[1];
        Instant[] firstTokenAt = new Instant[1];
        Instant[] lastProgressEmitAt = new Instant[1];
        TokenUsageHolder usageHolder = new TokenUsageHolder();
        String protocol = protocolOf(endpointConfig);
        PreparedRequest preparedRequest = prepareRequest(config);
        StringBuilder rawOutput = new StringBuilder();
        StringBuilder protocolOutput = new StringBuilder();

        try {
            Request request = new Request.Builder()
                    .url(preparedRequest.requestUrl())
                    .headers(preparedRequest.headers())
                    .post(RequestBody.create(preparedRequest.payloadBytes(), JSON_MEDIA_TYPE))
                    .build();

            EventSource.Factory eventSourceFactory = EventSources.createFactory(httpClient);
            eventSourceFactory.newEventSource(request, new EventSourceListener() {
                @Override
                public void onEvent(EventSource eventSource, String id, String type, String data) {
                    if (firstEventAt[0] == null) {
                        firstEventAt[0] = Instant.now();
                    }
                    appendProtocolFrame(protocolOutput, formatSseFrame(id, type, data));
                    if ("[DONE]".equals(data)) {
                        completeSuccess(future, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0] == null ? firstEventAt[0] : firstTokenAt[0], usageHolder, rawOutput.toString(), protocolOutput.toString(), progressListener);
                        eventSource.cancel();
                        return;
                    }
                    try {
                        JSONObject json = JSON.parseObject(data);
                        if (OPENAI_PROTOCOL.equals(protocol)) {
                            handleOpenAiEvent(json, future, eventSource, preparedRequest, scenario, requestIndex, requestStart, firstEventAt[0], firstTokenAt, lastProgressEmitAt, usageHolder, rawOutput, protocolOutput, progressListener);
                            return;
                        }
                        if (OPENAI_RESPONSES_PROTOCOL.equals(protocol)) {
                            handleOpenAiResponsesEvent(json, future, eventSource, preparedRequest, scenario, requestIndex, requestStart, firstEventAt[0], firstTokenAt, lastProgressEmitAt, usageHolder, rawOutput, protocolOutput, progressListener);
                            return;
                        }
                        handleAnthropicEvent(json, future, eventSource, preparedRequest, scenario, requestIndex, requestStart, firstEventAt[0], firstTokenAt, lastProgressEmitAt, usageHolder, rawOutput, protocolOutput, progressListener);
                    } catch (Exception ignored) {
                        // Keep the protocol transcript even when data is not parseable JSON.
                    }
                }

                @Override
                public void onClosed(EventSource eventSource) {
                    if (!future.isDone()) {
                        completeSuccess(future, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0] == null ? firstEventAt[0] : firstTokenAt[0], usageHolder, rawOutput.toString(), protocolOutput.toString(), progressListener);
                    }
                }

                @Override
                public void onFailure(EventSource eventSource, Throwable t, Response response) {
                    String message = t != null ? t.getMessage() : response == null ? "Unknown SSE failure" : "HTTP " + response.code();
                    Integer httpStatusCode = response == null ? null : response.code();
                    String errorBodyPreview = extractErrorBody(response);
                    String responseProtocolText = protocolOutput + (errorBodyPreview == null || errorBodyPreview.isBlank() ? "" : errorBodyPreview);
                    completeFailure(future, preparedRequest, scenario, requestIndex, requestStart, new IllegalStateException(message), rawOutput.toString(), responseProtocolText, httpStatusCode, errorBodyPreview, progressListener);
                }
            });

            return future.join();
        } catch (Exception e) {
            return failureMetrics(preparedRequest, scenario, requestIndex, requestStart, e, rawOutput.toString(), protocolOutput.toString(), null, null);
        }
    }

    private PreparedRequest prepareRequest(BenchmarkConfig.Defaults config) {
        byte[] payloadBytes = buildPayload(config, endpointConfig);
        Headers headers = buildHeaders(endpointConfig);
        return new PreparedRequest(
                buildUrl(endpointConfig),
                headers,
                payloadBytes,
                headersToJson(headers),
                sanitizedRequestBody(payloadBytes)
        );
    }

    private void handleAnthropicEvent(
            JSONObject json,
            CompletableFuture<RequestMetrics> future,
            EventSource eventSource,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstEventAt,
            Instant[] firstTokenAt,
            Instant[] lastProgressEmitAt,
            TokenUsageHolder usageHolder,
            StringBuilder rawOutput,
            StringBuilder protocolOutput,
            RequestProgressListener progressListener
    ) {
        String eventType = json.getString("type");
        if ("message_start".equals(eventType)) {
            JSONObject message = json.getJSONObject("message");
            JSONObject usage = message == null ? null : message.getJSONObject("usage");
            usageHolder.inputTokens = usage == null ? 0 : usage.getIntValue("input_tokens");
            usageHolder.outputTokens = usage == null ? 0 : usage.getIntValue("output_tokens");
        }
        if ("content_block_delta".equals(eventType)) {
            JSONObject delta = json.getJSONObject("delta");
            String text = delta == null ? null : delta.getString("text");
            if (text != null && !text.isEmpty()) {
                appendRawOutput(rawOutput, text);
                if (firstTokenAt[0] == null) {
                    firstTokenAt[0] = Instant.now();
                }
                emitProgress(progressListener, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0], lastProgressEmitAt, usageHolder, rawOutput.toString(), protocolOutput.toString(), true, null, null, null);
            }
        }
        if ("message_delta".equals(eventType)) {
            JSONObject usage = json.getJSONObject("usage");
            if (usage != null) {
                usageHolder.outputTokens = usage.getIntValue("output_tokens");
            }
        }
        if ("message_stop".equals(eventType)) {
            completeSuccess(future, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0] == null ? firstEventAt : firstTokenAt[0], usageHolder, rawOutput.toString(), protocolOutput.toString(), progressListener);
            eventSource.cancel();
        }
    }

    private void handleOpenAiEvent(
            JSONObject json,
            CompletableFuture<RequestMetrics> future,
            EventSource eventSource,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstEventAt,
            Instant[] firstTokenAt,
            Instant[] lastProgressEmitAt,
            TokenUsageHolder usageHolder,
            StringBuilder rawOutput,
            StringBuilder protocolOutput,
            RequestProgressListener progressListener
    ) {
        if (json.containsKey("usage")) {
            JSONObject usage = json.getJSONObject("usage");
            usageHolder.inputTokens = firstNonZero(usage.getIntValue("prompt_tokens"), usage.getIntValue("input_tokens"));
            usageHolder.outputTokens = firstNonZero(
                    usage.getIntValue("completion_tokens"),
                    usage.getIntValue("output_tokens"),
                    Math.max(0, usage.getIntValue("total_tokens") - usageHolder.inputTokens)
            );
        }
        JSONArray choices = json.getJSONArray("choices");
        if (choices == null || choices.isEmpty()) {
            return;
        }
        JSONObject firstChoice = choices.getJSONObject(0);
        if (firstChoice == null) {
            return;
        }
        JSONObject delta = firstChoice.getJSONObject("delta");
        if (delta != null) {
            String content = delta.getString("content");
            if (content != null && !content.isEmpty()) {
                appendRawOutput(rawOutput, content);
                if (firstTokenAt[0] == null) {
                    firstTokenAt[0] = Instant.now();
                }
                emitProgress(progressListener, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0], lastProgressEmitAt, usageHolder, rawOutput.toString(), protocolOutput.toString(), true, null, null, null);
            } else if (delta.containsKey("tool_calls") || delta.containsKey("function_call")) {
                appendRawOutput(rawOutput, JSON.toJSONString(delta));
                if (firstTokenAt[0] == null) {
                    firstTokenAt[0] = Instant.now();
                }
                emitProgress(progressListener, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0], lastProgressEmitAt, usageHolder, rawOutput.toString(), protocolOutput.toString(), true, null, null, null);
            }
        }
        String finishReason = firstChoice.getString("finish_reason");
        if (finishReason != null && !finishReason.isBlank()) {
            completeSuccess(future, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0] == null ? firstEventAt : firstTokenAt[0], usageHolder, rawOutput.toString(), protocolOutput.toString(), progressListener);
            eventSource.cancel();
        }
    }

    private void handleOpenAiResponsesEvent(
            JSONObject json,
            CompletableFuture<RequestMetrics> future,
            EventSource eventSource,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstEventAt,
            Instant[] firstTokenAt,
            Instant[] lastProgressEmitAt,
            TokenUsageHolder usageHolder,
            StringBuilder rawOutput,
            StringBuilder protocolOutput,
            RequestProgressListener progressListener
    ) {
        String type = json.getString("type");
        if ("response.output_text.delta".equals(type)) {
            String delta = json.getString("delta");
            if (delta != null && !delta.isEmpty()) {
                appendRawOutput(rawOutput, delta);
                if (firstTokenAt[0] == null) {
                    firstTokenAt[0] = Instant.now();
                }
                emitProgress(progressListener, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0], lastProgressEmitAt, usageHolder, rawOutput.toString(), protocolOutput.toString(), true, null, null, null);
            }
            return;
        }
        if ("response.function_call_arguments.delta".equals(type)) {
            String delta = json.getString("delta");
            if (delta != null && !delta.isEmpty()) {
                appendRawOutput(rawOutput, delta);
                if (firstTokenAt[0] == null) {
                    firstTokenAt[0] = Instant.now();
                }
                emitProgress(progressListener, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0], lastProgressEmitAt, usageHolder, rawOutput.toString(), protocolOutput.toString(), true, null, null, null);
            }
            return;
        }
        if ("response.completed".equals(type)) {
            JSONObject response = json.getJSONObject("response");
            if (response != null) {
                applyResponsesUsage(response.getJSONObject("usage"), usageHolder);
            }
            completeSuccess(future, preparedRequest, scenario, requestIndex, requestStart, firstTokenAt[0] == null ? firstEventAt : firstTokenAt[0], usageHolder, rawOutput.toString(), protocolOutput.toString(), progressListener);
            eventSource.cancel();
            return;
        }
        if ("response.failed".equals(type) || "error".equals(type)) {
            String message = json.getString("message");
            completeFailure(future, preparedRequest, scenario, requestIndex, requestStart, new IllegalStateException(message == null ? "OpenAI Responses stream failed" : message), rawOutput.toString(), protocolOutput.toString(), null, JSON.toJSONString(json), progressListener);
        }
    }

    private void applyResponsesUsage(JSONObject usage, TokenUsageHolder usageHolder) {
        if (usage == null) {
            return;
        }
        usageHolder.inputTokens = usage.getIntValue("input_tokens");
        usageHolder.outputTokens = usage.getIntValue("output_tokens");
    }

    private int firstNonZero(int... values) {
        for (int value : values) {
            if (value > 0) {
                return value;
            }
        }
        return 0;
    }

    private void completeSuccess(
            CompletableFuture<RequestMetrics> future,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstTokenAt,
            TokenUsageHolder usageHolder,
            String rawOutput,
            String responseProtocolText,
            RequestProgressListener progressListener
    ) {
        if (future.isDone()) {
            return;
        }
        RequestMetrics metrics = successMetrics(preparedRequest, scenario, requestIndex, requestStart, firstTokenAt, usageHolder, rawOutput, responseProtocolText);
        emitProgress(progressListener, metrics);
        future.complete(metrics);
    }

    private void completeFailure(
            CompletableFuture<RequestMetrics> future,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Exception error,
            String rawOutput,
            String responseProtocolText,
            Integer httpStatusCode,
            String errorBodyPreview,
            RequestProgressListener progressListener
    ) {
        if (future.isDone()) {
            return;
        }
        RequestMetrics metrics = failureMetrics(preparedRequest, scenario, requestIndex, requestStart, error, rawOutput, responseProtocolText, httpStatusCode, errorBodyPreview);
        emitProgress(progressListener, metrics);
        future.complete(metrics);
    }

    private RequestMetrics successMetrics(
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstTokenAt,
            TokenUsageHolder usageHolder,
            String rawOutput,
            String responseProtocolText
    ) {
        Instant requestEnd = Instant.now();
        TimingEventListener listener = timingFactory.current();
        OutputPayload outputPayload = toOutputPayload(rawOutput);
        OutputPayload protocolPayload = toProtocolPayload(responseProtocolText);
        return new RequestMetrics(
                scenario,
                endpointConfig.name(),
                requestIndex,
                true,
                listener != null && listener.connectionReused(),
                listener == null ? null : listener.connectionTimeMs(),
                millisBetween(requestStart, firstTokenAt == null ? requestEnd : firstTokenAt),
                millisBetween(requestStart, requestEnd),
                usageHolder.inputTokens,
                usageHolder.outputTokens,
                null,
                requestStart.toString(),
                firstTokenAt == null ? null : firstTokenAt.toString(),
                requestEnd.toString(),
                preparedRequest.requestUrl(),
                preparedRequest.requestHeadersText(),
                preparedRequest.requestBodyText(),
                protocolPayload.rawOutputText(),
                protocolPayload.rawOutputPreview(),
                protocolPayload.rawOutputTruncated(),
                protocolPayload.outputFormatHint(),
                outputPayload.rawOutputText(),
                outputPayload.rawOutputPreview(),
                outputPayload.rawOutputTruncated(),
                outputPayload.outputFormatHint(),
                null,
                null,
                null
        );
    }

    private RequestMetrics failureMetrics(
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Exception error,
            String rawOutput,
            String responseProtocolText,
            Integer httpStatusCode,
            String errorBodyPreview
    ) {
        Instant requestEnd = Instant.now();
        TimingEventListener listener = timingFactory.current();
        OutputPayload outputPayload = toOutputPayload(rawOutput);
        OutputPayload protocolPayload = toProtocolPayload(responseProtocolText);
        return new RequestMetrics(
                scenario,
                endpointConfig.name(),
                requestIndex,
                false,
                listener != null && listener.connectionReused(),
                listener == null ? null : listener.connectionTimeMs(),
                millisBetween(requestStart, requestEnd),
                millisBetween(requestStart, requestEnd),
                0,
                0,
                error.getMessage(),
                requestStart.toString(),
                null,
                requestEnd.toString(),
                preparedRequest.requestUrl(),
                preparedRequest.requestHeadersText(),
                preparedRequest.requestBodyText(),
                protocolPayload.rawOutputText(),
                protocolPayload.rawOutputPreview(),
                protocolPayload.rawOutputTruncated(),
                protocolPayload.outputFormatHint(),
                outputPayload.rawOutputText(),
                outputPayload.rawOutputPreview(),
                outputPayload.rawOutputTruncated(),
                outputPayload.outputFormatHint(),
                httpStatusCode,
                error.getClass().getSimpleName(),
                trim(errorBodyPreview, RAW_PREVIEW_LIMIT)
        );
    }

    private void emitProgress(RequestProgressListener progressListener, RequestMetrics metrics) {
        if (progressListener != null) {
            progressListener.onUpdate(endpointConfig.name(), metrics);
        }
    }

    private void emitProgress(
            RequestProgressListener progressListener,
            PreparedRequest preparedRequest,
            String scenario,
            int requestIndex,
            Instant requestStart,
            Instant firstTokenAt,
            Instant[] lastProgressEmitAt,
            TokenUsageHolder usageHolder,
            String rawOutput,
            String responseProtocolText,
            boolean success,
            Integer httpStatusCode,
            String errorCode,
            String errorBodyPreview
    ) {
        if (progressListener == null) {
            return;
        }
        Instant now = Instant.now();
        if (lastProgressEmitAt[0] != null && millisBetween(lastProgressEmitAt[0], now) < PROGRESS_EMIT_INTERVAL_MS) {
            return;
        }
        lastProgressEmitAt[0] = now;
        TimingEventListener listener = timingFactory.current();
        OutputPayload outputPayload = toOutputPayload(rawOutput);
        OutputPayload protocolPayload = toProtocolPayload(responseProtocolText);
        progressListener.onUpdate(endpointConfig.name(), new RequestMetrics(
                scenario,
                endpointConfig.name(),
                requestIndex,
                success,
                listener != null && listener.connectionReused(),
                listener == null ? null : listener.connectionTimeMs(),
                millisBetween(requestStart, firstTokenAt == null ? now : firstTokenAt),
                millisBetween(requestStart, now),
                usageHolder.inputTokens,
                usageHolder.outputTokens,
                null,
                requestStart.toString(),
                firstTokenAt == null ? null : firstTokenAt.toString(),
                null,
                preparedRequest.requestUrl(),
                preparedRequest.requestHeadersText(),
                preparedRequest.requestBodyText(),
                protocolPayload.rawOutputText(),
                protocolPayload.rawOutputPreview(),
                protocolPayload.rawOutputTruncated(),
                protocolPayload.outputFormatHint(),
                outputPayload.rawOutputText(),
                outputPayload.rawOutputPreview(),
                outputPayload.rawOutputTruncated(),
                outputPayload.outputFormatHint(),
                httpStatusCode,
                errorCode,
                trim(errorBodyPreview, RAW_PREVIEW_LIMIT)
        ));
    }

    @Override
    public void close() {
        httpClient.connectionPool().evictAll();
        httpClient.dispatcher().executorService().shutdown();
    }

    private static final class TokenUsageHolder {
        private int inputTokens;
        private int outputTokens;
    }

    private record OutputPayload(
            String rawOutputText,
            String rawOutputPreview,
            boolean rawOutputTruncated,
            String outputFormatHint
    ) {
    }

    private record PreparedRequest(
            String requestUrl,
            Headers headers,
            byte[] payloadBytes,
            String requestHeadersText,
            String requestBodyText
    ) {
    }
}

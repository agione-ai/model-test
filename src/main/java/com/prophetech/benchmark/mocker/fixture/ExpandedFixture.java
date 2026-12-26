package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;
import org.slf4j.LoggerFactory;

import java.util.List;
import java.util.Set;

import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.object;

/** 仅处理专用隔离路由上的合成标记；所有收包证据均投影为固定字段和值。 */
public record ExpandedFixture(String nonce, String scenario, String text, String errorParam,
                              List<ToolCallSpec> tools, JSONObject observed) {
    private static final Set<String> SAFE = Set.of("scene3-stop", "bad-type", "message.output_text.logprobs");
    private static final List<String> FIELDS = List.of("top_p", "top_k", "stop", "stop_sequences", "logprobs", "top_logprobs",
            "stream", "temperature", "parallel_tool_calls", "max_tokens", "max_completion_tokens", "max_output_tokens",
            "expand_gate", "expand_value");

    public static ExpandedFixture parse(MockerProtocol protocol, JSONObject body) {
        var request = FeatureFixtureRequest.parse(protocol, body);
        if (request == null || !request.scenario().startsWith("expand-")) return null;
        return switch (request.scenario()) {
            case "expand-params" -> params(request);
            case "expand-conflict" -> {
                boolean conflict = body.containsKey("conversation") && body.containsKey("previous_response_id");
                yield finish(request, conflict ? "previous_response_id" : null,
                        JSONObject.of("matched", conflict), null, List.of());
            }
            case "expand-schema", "expand-image-url", "expand-file", "expand-audio" -> ExpandedFixtureContent.evaluate(request);
            case "expand-inline-png" -> {
                var observed = new JSONObject();
                String error = FeatureFixturePayloads.imageError(request, observed);
                yield finish(request, error, observed, null, List.of());
            }
            case "expand-basic-schema" -> {
                var observed = new JSONObject();
                String error = FeatureFixturePayloads.schemaError(request, observed);
                yield finish(request, error, observed, JSONObject.of("nonce", request.nonce(), "ok", true).toJSONString(), List.of());
            }
            case "expand-history-start" -> finish(request, null, new JSONObject(), null, List.of());
            case "expand-history-replay" -> {
                // 只验证客户端重发的固定合成历史，不使用服务端 store 或会话资源。
                boolean matched = request.messages().size() == 3
                        && request.messages().stream().map(FeatureFixtureRequest::object)
                        .anyMatch(o -> "assistant".equals(o.get("role")) && ("expanded-ok:" + request.nonce()).equals(o.get("content")));
                yield finish(request, matched ? null : "messages", JSONObject.of("historyMatched", matched), null, List.of());
            }
            case "expand-schema-path", "expand-schema-unknown" -> {
                var format = object(object(body.get("output_config")).get("format"));
                boolean parent = "expand-schema-path".equals(request.scenario());
                String target = parent ? "output_config.format" : "output_config.format.scene3_missing";
                yield finish(request, target, JSONObject.of("parentPresent", !format.isEmpty(),
                        "unknownPresent", format.containsKey("scene3_missing")), null, List.of());
            }
            case "expand-terminal-cut", "expand-terminal-refusal" -> finish(request, null, new JSONObject(), null, List.of());
            case "expand-reason", "expand-reason-unsupported", "expand-reason-wire", "expand-reason-replay" -> ReasoningFixture.evaluate(request);
            case "expand-multi", "expand-multi-result" -> ExpandedToolFixture.evaluate(request);
            default -> null;
        };
    }

    private static ExpandedFixture params(FeatureFixtureRequest req) {
        var input = req.body();
        var output = new JSONObject();
        for (String field : FIELDS) if (input.containsKey(field)) output.put(field, safe(input.get(field)));
        if (input.get("stream_options") instanceof JSONObject o && o.containsKey("include_usage")) {
            output.put("stream_options.include_usage", safe(o.get("include_usage")));
        }
        if (input.get("include") instanceof JSONArray a && a.size() <= 2) output.put("include", a.stream().map(ExpandedFixture::safe).toList());
        String error = null;
        if (input.containsKey("top_p")) {
            Object v = input.get("top_p");
            if (!(v instanceof Number n) || n.doubleValue() < 0 || n.doubleValue() > 1) error = "top_p";
        }
        if (Boolean.FALSE.equals(input.get("stream")) && output.containsKey("stream_options.include_usage")) error = "stream_options";
        return finish(req, error, output, null, List.of());
    }

    private static Object safe(Object value) {
        if (value == null) return "[null]";
        if (value instanceof Boolean || value instanceof Number) return value;
        if (value instanceof String s && SAFE.contains(s)) return s;
        if (value instanceof JSONArray array && array.size() <= 2) {
            return array.stream().map(item -> item instanceof String s && SAFE.contains(s) ? s : "[other]").toList();
        }
        return "[other]";
    }

    static ExpandedFixture finish(FeatureFixtureRequest req, String error, JSONObject observed, String text, List<ToolCallSpec> calls) {
        return new ExpandedFixture(req.nonce(), req.scenario(), text == null ? "expanded-ok:" + req.nonce() : text, error, calls, observed);
    }

    public JSONObject errorDetails(MockerProtocol protocol, boolean chinese) {
        // Messages 以可归因的固定参数说明呈现，不添加 OpenAI 专用 param 字段。
        boolean unsupported = "expand-reason-unsupported".equals(scenario);
        var error = JSONObject.of("type", "invalid_request_error", "message", unsupported
                ? (chinese ? "不支持参数 '" + errorParam + "'。" : "Unsupported parameter: '" + errorParam + "'.")
                : (chinese ? "参数 '" + errorParam + "' 的值无效。" : "Invalid value for '" + errorParam + "'."));
        if (protocol != MockerProtocol.ANTHROPIC_MESSAGES) {
            error.put("code", unsupported ? "unsupported_parameter" : "invalid_value");
            error.put("param", errorParam);
        }
        return error;
    }

    public void record(String code) {
        var data = JSONObject.of("code", code, "nonce", nonce, "scenario", scenario, "observed", observed);
        if (errorParam != null) data.put("errorParam", errorParam);
        LoggerFactory.getLogger(ExpandedFixture.class).info("EXPANDED_FIXTURE_EVIDENCE {}", data.toJSONString());
    }

    public FixtureWire wire(MockerProtocol protocol, String providerModel) {
        return switch (scenario) {
            case "expand-terminal-cut", "expand-terminal-refusal" ->
                    FixtureWire.terminal(protocol, nonce, providerModel, "expand-terminal-cut".equals(scenario));
            case "expand-reason-wire" -> FixtureWire.reasoning(protocol, nonce, providerModel);
            default -> null;
        };
    }
}

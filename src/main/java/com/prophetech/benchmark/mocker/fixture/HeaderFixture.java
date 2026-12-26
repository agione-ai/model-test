package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;

import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/** 仅用于已鉴权的专用三协议夹具；不回显请求头，也不记录凭据值。 */
public record HeaderFixture(String nonce, String scenario) {
    private static final Pattern MARKER = Pattern.compile("header-fixture:(json|sse|reject|parameter|limited|quota|fault):([a-f0-9]{32})");
    private static final List<String> CREDENTIALS = List.of("authorization", "x-api-key", "api-key", "apikey", "x-goog-api-key", "proxy-authorization");
    private static final Set<String> MEDIA = Set.of("application/json", "text/event-stream");

    public static HeaderFixture parse(MockerProtocol protocol, JSONObject body) {
        String prompt = null;
        if (protocol == MockerProtocol.OPENAI_RESPONSES) {
            if (body.get("input") instanceof String value) prompt = value;
        } else if (body.get("messages") instanceof com.alibaba.fastjson2.JSONArray turns && !turns.isEmpty()
                && turns.get(0) instanceof JSONObject first && "user".equals(first.getString("role"))
                && first.get("content") instanceof String value) {
            prompt = value;
        }
        var marker = MARKER.matcher(prompt == null ? "" : prompt);
        return marker.matches() ? new HeaderFixture(marker.group(2), marker.group(1)) : null;
    }

    public HttpStatus status() {
        return switch (scenario) {
            case "reject", "parameter" -> HttpStatus.BAD_REQUEST;
            case "limited", "quota" -> HttpStatus.TOO_MANY_REQUESTS;
            case "fault" -> HttpStatus.SERVICE_UNAVAILABLE;
            default -> HttpStatus.OK;
        };
    }

    public JSONObject errorDetails(MockerProtocol protocol, boolean chinese) {
        var details = JSONObject.of("type", switch (scenario) {
            case "reject", "parameter" -> "invalid_request_error";
            case "limited", "quota" -> "rate_limit_error";
            default -> "api_error";
        });
        if ("quota".equals(scenario)) {
            // 供应商扩展码触发网关自己的禁止重试规则；不依赖上游 x-should-retry。
            details.put("code", "SetLimitExceeded");
        } else if (protocol != MockerProtocol.ANTHROPIC_MESSAGES) {
            details.put("code", switch (scenario) {
                case "reject", "parameter" -> "invalid_value";
                case "limited" -> "rate_limit_exceeded";
                default -> "service_unavailable";
            });
            if ("reject".equals(scenario)) details.put("param", "model");
            if ("parameter".equals(scenario)) details.put("param", "temperature");
        }
        if ("parameter".equals(scenario)) {
            // Messages 使用明确的字段说明，不给标准错误响应添加 OpenAI 的 param 属性。
            details.put("message", chinese ? "temperature 必须在 [0, 0.2] 范围内。" : "temperature must be in [0, 0.2].");
        }
        return details;
    }

    public HttpHeaders responseHeaders(MockerProtocol protocol) {
        HttpHeaders headers = new HttpHeaders();
        headers.set(protocol == MockerProtocol.ANTHROPIC_MESSAGES ? "request-id" : "x-request-id", "mock-" + nonce);
        headers.setCacheControl("sse".equals(scenario) ? "no-cache" : "no-store");
        headers.set(protocol == MockerProtocol.ANTHROPIC_MESSAGES ? "anthropic-ratelimit-requests-limit" : "x-ratelimit-limit-requests", "77");
        if ("limited".equals(scenario) || "quota".equals(scenario)) headers.set("Retry-After", "30");
        if (status().isError() && !"quota".equals(scenario)) {
            headers.set("x-should-retry", status().is4xxClientError() && status() != HttpStatus.TOO_MANY_REQUESTS
                    ? "false" : "true");
        }
        return headers;
    }

    public void record(String code, HttpServletRequest request, List<String> upstreamKeys) {
        var evidence = JSONObject.of("nonce", nonce, "mockerCode", code, "scenario", scenario,
                "contentType", media(request.getContentType()), "accept", media(request.getHeader("Accept")),
                "version", safe(request.getHeader("anthropic-version"), Set.of("2023-06-01", "2026-10-21")),
                "beta", safe(request.getHeader("anthropic-beta"), Set.of("header-contract-2026-12-26")),
                "custom", safe(request.getHeader("X-Contract-Probe"), Set.of("probe-" + nonce)),
                "platformHeaderPresent", request.getHeader("X-Agione-Contract-Probe") != null);
        int expected = 0;
        int unexpected = 0;
        for (String name : CREDENTIALS) {
            var values = request.getHeaders(name);
            while (values != null && values.hasMoreElements()) {
                String value = values.nextElement();
                if ("authorization".equals(name) && value.regionMatches(true, 0, "Bearer ", 0, 7)) value = value.substring(7);
                if (upstreamKeys.contains(value)) expected++; else unexpected++;
            }
        }
        evidence.put("upstreamCredentialPresent", expected > 0);
        evidence.put("unexpectedCredentialPresent", unexpected > 0);
        LoggerFactory.getLogger(HeaderFixture.class).info("HEADER_FIXTURE_EVIDENCE {}", evidence.toJSONString());
    }

    private static String media(String value) {
        return safe(value == null ? null : value.split(";", 2)[0].trim().toLowerCase(Locale.ROOT), MEDIA);
    }

    private static String safe(String value, Set<String> allowed) {
        return value == null ? "[absent]" : allowed.contains(value) ? value : "[other]";
    }
}

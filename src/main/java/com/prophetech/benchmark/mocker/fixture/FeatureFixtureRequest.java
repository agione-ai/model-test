package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;

import java.util.regex.Pattern;

/** 只从协议输入和最近的 user 消息取受控用例标记。 */
record FeatureFixtureRequest(MockerProtocol protocol, JSONObject body, JSONArray messages, JSONObject user,
                             String scenario, String nonce) {
    static final Pattern NONCE = Pattern.compile("[0-9a-f]{32}");
    private static final Pattern MARKER = Pattern.compile("feature-fixture:(schema|image|state-write|state-read|cache|cache-reject-key|expand-params|expand-conflict|expand-schema|expand-image-url|expand-file|expand-audio|expand-multi|expand-multi-result|expand-schema-path|expand-schema-unknown|expand-terminal-cut|expand-terminal-refusal|expand-reason|expand-reason-unsupported|expand-reason-wire|expand-reason-replay|expand-inline-png|expand-basic-schema|expand-history-start|expand-history-replay):([0-9a-f]{32})");

    static FeatureFixtureRequest parse(MockerProtocol protocol, JSONObject body) {
        Object input = body.get(protocol == MockerProtocol.OPENAI_RESPONSES ? "input" : "messages");
        var messages = input instanceof JSONArray a ? a : new JSONArray();
        var user = new JSONObject();
        Object content = input instanceof String ? input : null;
        for (int i = messages.size() - 1; i >= 0; i--) {
            JSONObject message = object(messages.get(i));
            if ("user".equals(message.getString("role"))) {
                user = message;
                content = user.get("content");
                break;
            }
        }
        if (content instanceof JSONArray parts && !parts.isEmpty()) {
            content = object(parts.getFirst()).get("text");
            if (content == null) {
                // Messages 工具结果必须排在用户续接文本前；只为专用多工具用例识别后续标记。
                content = parts.stream().map(FeatureFixtureRequest::object).map(p -> p.get("text"))
                        .filter(t -> t instanceof String s && (s.startsWith("feature-fixture:expand-multi-result:") || s.startsWith("feature-fixture:expand-reason-replay:")))
                        .findFirst().orElse(null);
            }
        }
        var matcher = MARKER.matcher(content instanceof String value ? value : "");
        return matcher.matches() ? new FeatureFixtureRequest(protocol, body, messages, user, matcher.group(1), matcher.group(2)) : null;
    }

    static JSONObject object(Object value) { return value instanceof JSONObject o ? o : new JSONObject(); }
    static JSONObject block(Object content, int index) {
        return content instanceof JSONArray a && a.size() > index ? object(a.get(index)) : new JSONObject();
    }
}

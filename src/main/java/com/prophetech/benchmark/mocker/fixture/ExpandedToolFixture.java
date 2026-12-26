package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.ToolCallSpec;

import java.util.HashSet;
import java.util.List;


final class ExpandedToolFixture {
    private ExpandedToolFixture() {}

    static ExpandedFixture evaluate(FeatureFixtureRequest req) {
        var calls = List.of(call(req.nonce(), "alpha"), call(req.nonce(), "beta"));
        if ("expand-multi".equals(req.scenario())) {
            var declarations = req.body().getJSONArray("tools");
            var names = declarations == null ? List.of() : declarations.stream().map(FeatureFixtureRequest::object)
                    .map(d -> d.get("function") instanceof JSONObject f ? f : d).map(d -> d.getString("name")).toList();
            boolean matched = names.equals(calls.stream().map(ToolCallSpec::name).toList());
            return ExpandedFixture.finish(req, matched ? null : "tools", JSONObject.of("matched", matched), null, matched ? calls : List.of());
        }
        return results(req, calls);
    }

    private static ToolCallSpec call(String nonce, String name) {
        return new ToolCallSpec("call_" + nonce + "_" + name, "scene3_" + name, JSONObject.of("key", name), null);
    }

    private static ExpandedFixture results(FeatureFixtureRequest req, List<ToolCallSpec> calls) {
        String path = switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS, ANTHROPIC_MESSAGES -> "messages";
            default -> "input";
        };
        var submitted = switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS -> req.messages().stream().map(FeatureFixtureRequest::object)
                    .filter(o -> "tool".equals(o.getString("role"))).toList();
            case OPENAI_RESPONSES -> req.messages().stream().map(FeatureFixtureRequest::object)
                    .filter(o -> "function_call_output".equals(o.getString("type"))).toList();
            default -> req.user().get("content") instanceof JSONArray array ? array.stream().map(FeatureFixtureRequest::object)
                    .filter(o -> "tool_result".equals(o.getString("type"))).toList() : List.<JSONObject>of();
        };
        String idField = switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS -> "tool_call_id";
            case OPENAI_RESPONSES -> "call_id";
            default -> "tool_use_id";
        };
        String outputField = "call_id".equals(idField) ? "output" : "content";
        var seen = new HashSet<String>();
        boolean valid = submitted.stream().allMatch(o -> {
            String id = o.getString(idField);
            return seen.add(id) && calls.stream().anyMatch(c -> c.id().equals(id) && c.name().equals(o.get(outputField)));
        }) && seen.size() == calls.size();
        var observed = JSONObject.of("matched", valid, "resultCount", submitted.size());
        if (req.protocol() == MockerProtocol.OPENAI_CHAT_COMPLETIONS) {
            // 区分 assistant.content 的显式 null、空字符串和缺失，不记录真实内容。
            var assistant = req.messages().stream().map(FeatureFixtureRequest::object)
                    .filter(o -> "assistant".equals(o.getString("role"))).findFirst().orElseGet(JSONObject::new);
            Object content = assistant.get("content");
            observed.put("assistantContentShape", !assistant.containsKey("content") ? "absent"
                    : content == null ? "null" : "".equals(content) ? "empty" : "other");
        }
        return ExpandedFixture.finish(req, valid ? null : path, observed, null, List.of());
    }
}

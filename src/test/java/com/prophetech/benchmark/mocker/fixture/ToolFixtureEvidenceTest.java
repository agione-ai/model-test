package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ToolFixtureEvidenceTest {
    @ParameterizedTest
    @ValueSource(strings = {"auto", "none", "required", "any", "non-contract-value"})
    void choiceModesAreVisibleOnlyAtTheTwoContractPaths(String input) {
        String expected = input.equals("non-contract-value") ? "[redacted]" : input;
        var scalar = (JSONObject) ToolFixtureEvidence.project(JSONObject.of("tool_choice", input, "text", input), 0);
        assertEquals(expected, scalar.getString("tool_choice"));
        assertEquals("[redacted]", scalar.getString("text"));

        var object = (JSONObject) ToolFixtureEvidence.project(JSONObject.of(
                "tool_choice", JSONObject.of("type", input, "name", input),
                "tools", JSONArray.of(JSONObject.of("type", input, "tool_choice", input))), 0);
        assertEquals(expected, object.getJSONObject("tool_choice").getString("type"));
        assertEquals("[redacted]", object.getJSONObject("tool_choice").getString("name"));
        var nested = object.getJSONArray("tools").getJSONObject(0);
        assertEquals("[redacted]", nested.getString("type"));
        assertEquals("[redacted]", nested.getString("tool_choice"));
    }
}

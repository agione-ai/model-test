package com.prophetech.benchmark.mocker.runtime;

import java.util.List;

public record MockerSample(
        String name,
        String protocol,
        List<String> textFragments,
        List<ToolCallSpec> toolCalls
) {
    public List<String> safeTextFragments() {
        return textFragments == null || textFragments.isEmpty()
                ? List.of("The local model mocker generated a protocol-compatible response.")
                : textFragments;
    }

    public List<ToolCallSpec> safeToolCalls() {
        return toolCalls == null ? List.of() : toolCalls;
    }
}

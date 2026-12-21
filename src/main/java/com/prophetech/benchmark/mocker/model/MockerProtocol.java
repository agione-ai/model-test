package com.prophetech.benchmark.mocker.model;

public enum MockerProtocol {
    OPENAI_CHAT_COMPLETIONS,
    OPENAI_RESPONSES,
    ANTHROPIC_MESSAGES,
    VOLC_IMAGE_GENERATIONS,
    ALI_IMAGE_GENERATIONS,
    VOLC_VIDEO_TASKS,
    ALI_VIDEO_TASKS,
    MINIMAX_SPEECH_T2A;

    public static MockerProtocol of(String value) {
        if (value == null || value.isBlank()) {
            return OPENAI_CHAT_COMPLETIONS;
        }
        return MockerProtocol.valueOf(value.trim().toUpperCase());
    }

    public boolean taskBased() {
        return this == VOLC_VIDEO_TASKS || this == ALI_VIDEO_TASKS;
    }

    public boolean supportsTaskQuery() {
        return taskBased() || this == ALI_IMAGE_GENERATIONS;
    }
}

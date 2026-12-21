package com.prophetech.benchmark.mocker.model;

public enum StreamPacingMode {
    TOKEN_RATE,
    EVEN_DURATION;

    public static StreamPacingMode of(String value) {
        if (value == null || value.isBlank()) {
            return TOKEN_RATE;
        }
        return StreamPacingMode.valueOf(value.trim().toUpperCase());
    }
}

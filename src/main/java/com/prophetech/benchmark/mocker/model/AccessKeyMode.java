package com.prophetech.benchmark.mocker.model;

public enum AccessKeyMode {
    ANY,
    SINGLE,
    MULTIPLE;

    public static AccessKeyMode of(String value) {
        if (value == null || value.isBlank()) {
            return ANY;
        }
        return AccessKeyMode.valueOf(value.trim().toUpperCase());
    }
}

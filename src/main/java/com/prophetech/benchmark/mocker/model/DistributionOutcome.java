package com.prophetech.benchmark.mocker.model;

public enum DistributionOutcome {
    SUCCESS,
    ERROR;

    public static DistributionOutcome of(String value) {
        if (value == null || value.isBlank()) {
            return SUCCESS;
        }
        return DistributionOutcome.valueOf(value.trim().toUpperCase());
    }
}

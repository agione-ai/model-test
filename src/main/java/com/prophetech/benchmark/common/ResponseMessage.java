package com.prophetech.benchmark.common;

public record ResponseMessage<T>(
        int code,
        String message,
        boolean success,
        T data
) {

    public static <T> ResponseMessage<T> success(T data) {
        return new ResponseMessage<>(0, "ok", true, data);
    }

    public static <T> ResponseMessage<T> failure(int code, String message) {
        return new ResponseMessage<>(code, message, false, null);
    }
}

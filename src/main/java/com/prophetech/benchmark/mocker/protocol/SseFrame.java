package com.prophetech.benchmark.mocker.protocol;

public record SseFrame(
        String eventName,
        String data,
        boolean contentFrame
) {
    public static SseFrame unnamed(String data, boolean contentFrame) {
        return new SseFrame(null, data, contentFrame);
    }

    public static SseFrame named(String eventName, String data, boolean contentFrame) {
        return new SseFrame(eventName, data, contentFrame);
    }
}

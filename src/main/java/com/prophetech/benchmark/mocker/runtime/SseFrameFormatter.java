package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.protocol.SseFrame;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;

@Component
public class SseFrameFormatter {
    private static final String FIELD_SEPARATOR = ": ";
    private static final String LINE_SEPARATOR = "\n";
    private static final String FRAME_SEPARATOR = "\n";

    public byte[] format(SseFrame frame) {
        StringBuilder builder = new StringBuilder();
        if (frame.eventName() != null && !frame.eventName().isBlank()) {
            builder.append("event").append(FIELD_SEPARATOR).append(frame.eventName()).append(LINE_SEPARATOR);
        }
        appendData(builder, frame.data());
        builder.append(FRAME_SEPARATOR);
        return builder.toString().getBytes(StandardCharsets.UTF_8);
    }

    private void appendData(StringBuilder builder, String data) {
        String safeData = data == null ? "" : data;
        String[] lines = safeData.split("\\R", -1);
        for (String line : lines) {
            builder.append("data").append(FIELD_SEPARATOR).append(line).append(LINE_SEPARATOR);
        }
    }
}

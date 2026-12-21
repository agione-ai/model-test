package com.prophetech.benchmark.mocker.runtime;

import org.springframework.stereotype.Component;

import java.util.List;

@Component
public class SampleTextGenerator {
    private static final int APPROX_CHARS_PER_TOKEN = 4;

    public String generate(MockerSample sample, int outputTokens) {
        int targetChars = Math.max(1, outputTokens * APPROX_CHARS_PER_TOKEN);
        List<String> fragments = sample.safeTextFragments();
        StringBuilder builder = new StringBuilder(Math.min(targetChars, 4_200_000));
        int index = 0;
        while (builder.length() < targetChars) {
            if (!builder.isEmpty()) {
                builder.append('\n');
            }
            builder.append(fragments.get(index % fragments.size()));
            index += 1;
        }
        if (builder.length() > targetChars) {
            return builder.substring(0, targetChars);
        }
        return builder.toString();
    }
}

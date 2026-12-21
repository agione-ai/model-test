package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Component
public class MockerSampleRepository {
    private final Map<String, MockerSample> cache = new ConcurrentHashMap<>();

    public MockerSample load(String samplePath) {
        return cache.computeIfAbsent(samplePath, this::loadUncached);
    }

    private MockerSample loadUncached(String samplePath) {
        try {
            ClassPathResource resource = new ClassPathResource(samplePath);
            if (!resource.exists()) {
                throw new IllegalArgumentException("Mocker sample file not found.");
            }
            String text = resource.getContentAsString(StandardCharsets.UTF_8);
            MockerSample sample = JSON.parseObject(text, MockerSample.class);
            if (sample == null) {
                throw new IllegalArgumentException("Mocker sample file is invalid.");
            }
            return sample;
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("Unable to load mocker sample file.", e);
        }
    }
}

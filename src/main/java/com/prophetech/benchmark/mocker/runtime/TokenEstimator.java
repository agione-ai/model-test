package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import org.springframework.stereotype.Component;

import java.util.concurrent.ThreadLocalRandom;

@Component
public class TokenEstimator {
    static final int CACHE_HIT_PERCENT = 95;
    static final int MIN_CACHE_TOKEN_PERCENT = 80;
    static final int MAX_CACHE_TOKEN_PERCENT = 90;

    public int estimateInputTokens(JSONObject requestBody) {
        int textTokens = estimateObject(requestBody);
        int structuralTokens = Math.max(24, JSON.toJSONString(requestBody).length() / 12);
        return Math.max(1, textTokens + structuralTokens);
    }

    public int estimateCacheTokens(JSONObject requestBody, int inputTokens) {
        if (inputTokens <= 0 || !cacheHit()) {
            return 0;
        }
        return estimateCachedInputTokens(inputTokens, cacheTokenPercent());
    }

    boolean cacheHit() {
        return ThreadLocalRandom.current().nextInt(100) < CACHE_HIT_PERCENT;
    }

    int cacheTokenPercent() {
        return ThreadLocalRandom.current().nextInt(MIN_CACHE_TOKEN_PERCENT, MAX_CACHE_TOKEN_PERCENT + 1);
    }

    int estimateCachedInputTokens(int inputTokens, int cacheTokenPercent) {
        // 命中缓存时，在输入 token 的 80%-90% 区间内模拟本次读取的缓存量。
        int boundedPercent = Math.max(MIN_CACHE_TOKEN_PERCENT, Math.min(MAX_CACHE_TOKEN_PERCENT, cacheTokenPercent));
        int cachedTokens = Math.toIntExact(Math.round(inputTokens * (boundedPercent / 100.0d)));
        return Math.min(inputTokens, Math.max(1, cachedTokens));
    }

    public int estimateTextTokens(String text) {
        if (text == null || text.isBlank()) {
            return 0;
        }
        return Math.max(1, text.length() / 4);
    }

    private int estimateObject(Object value) {
        if (value == null) {
            return 0;
        }
        if (value instanceof String text) {
            return estimateTextTokens(text);
        }
        if (value instanceof JSONArray array) {
            int total = 0;
            for (Object item : array) {
                total += estimateObject(item);
            }
            return total;
        }
        if (value instanceof JSONObject object) {
            int total = 0;
            for (String key : object.keySet()) {
                total += estimateTextTokens(key);
                total += estimateObject(object.get(key));
            }
            return total;
        }
        return estimateTextTokens(String.valueOf(value));
    }
}

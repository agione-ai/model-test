package com.prophetech.benchmark.mocker.monitoring;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;

@Component
public class MockerRequestIdentityResolver {
    private static final String ANONYMOUS_AK = "anonymous";
    private static final String UNKNOWN_PLATFORM = "unknown";

    public String platform(HttpServletRequest request) {
        String platform = firstHeader(request, "x-mocker-platform", "x-model-platform", "x-client-platform");
        if (platform == null || platform.isBlank()) {
            platform = UNKNOWN_PLATFORM;
        }
        return sanitize(platform, UNKNOWN_PLATFORM);
    }

    public String accessKeyFingerprint(HttpServletRequest request) {
        String accessKey = extractAccessKey(request);
        if (accessKey == null || accessKey.isBlank()) {
            return ANONYMOUS_AK;
        }
        return "ak_" + sha256(accessKey).substring(0, 12);
    }

    public String extractAccessKey(HttpServletRequest request) {
        String authorization = request.getHeader("Authorization");
        if (authorization != null && authorization.toLowerCase(Locale.ROOT).startsWith("bearer ")) {
            return authorization.substring("bearer ".length()).trim();
        }
        String xApiKey = request.getHeader("x-api-key");
        if (xApiKey != null && !xApiKey.isBlank()) {
            return xApiKey.trim();
        }
        String apiKey = request.getHeader("api-key");
        if (apiKey != null && !apiKey.isBlank()) {
            return apiKey.trim();
        }
        return null;
    }

    private String firstHeader(HttpServletRequest request, String... names) {
        for (String name : names) {
            String value = request.getHeader(name);
            if (value != null && !value.isBlank()) {
                return value;
            }
        }
        return null;
    }

    private String sanitize(String value, String fallback) {
        String normalized = value.trim().replaceAll("[^A-Za-z0-9_.:-]", "_");
        if (normalized.isBlank()) {
            return fallback;
        }
        return normalized.length() > 64 ? normalized.substring(0, 64) : normalized;
    }

    private String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 algorithm is not available.", e);
        }
    }
}

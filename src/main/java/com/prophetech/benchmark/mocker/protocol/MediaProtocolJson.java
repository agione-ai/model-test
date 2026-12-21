package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTask;
import com.prophetech.benchmark.mocker.runtime.MockerMediaTaskStatus;

import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class MediaProtocolJson {
    private static final Pattern PIXEL_SIZE = Pattern.compile("(?i)(\\d+)\\s*[x*]\\s*(\\d+)");
    private static final String MOCK_IMAGE_BASE64 =
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=";

    private MediaProtocolJson() {
    }

    static String requestedSize(JSONObject requestBody, String defaultSize) {
        if (requestBody == null) {
            return defaultSize;
        }
        String size = requestBody.getString("size");
        if (size == null || size.isBlank()) {
            JSONObject parameters = requestBody.getJSONObject("parameters");
            size = parameters == null ? null : parameters.getString("size");
        }
        if (size == null || size.isBlank()) {
            return defaultSize;
        }
        return size.trim().replace('*', 'x');
    }

    static int requestedImageCount(JSONObject requestBody) {
        if (requestBody == null) {
            return 1;
        }
        Integer n = requestBody.getInteger("n");
        if (n == null) {
            JSONObject parameters = requestBody.getJSONObject("parameters");
            n = parameters == null ? null : parameters.getInteger("n");
        }
        if (n == null && "auto".equalsIgnoreCase(requestBody.getString("sequential_image_generation"))) {
            JSONObject options = requestBody.getJSONObject("sequential_image_generation_options");
            n = options == null ? null : options.getInteger("max_images");
        }
        return Math.max(1, Math.min(n == null ? 1 : n, 15));
    }

    static JSONArray imageData(MockCompletionPlan plan, String size, boolean base64) {
        int count = requestedImageCount(plan.requestBody());
        JSONArray data = new JSONArray();
        for (int index = 0; index < count; index += 1) {
            JSONObject item = new JSONObject();
            if (base64) {
                item.put("b64_json", MOCK_IMAGE_BASE64);
            } else {
                item.put("url", imageUrl(plan.id(), index));
            }
            item.put("size", size);
            data.add(item);
        }
        return data;
    }

    static String imageUrl(String id, int index) {
        return publicAssetUrl("/media/mocker-image.png");
    }

    static String videoUrl(MockerMediaTask task) {
        return publicAssetUrl("/media/mocker-video.mp4");
    }

    static String lastFrameUrl(MockerMediaTask task) {
        return publicAssetUrl("/media/mocker-image.png");
    }

    /**
     * 未配置公网基址时返回相对路径，避免把部署机内网地址写入协议响应。
     * 跨机联调场景通过 MODEL_TESTER_PUBLIC_BASE_URL 显式配置可达地址。
     */
    static String publicAssetUrl(String path) {
        String baseUrl = System.getProperty("model.tester.public-base-url");
        if (baseUrl == null || baseUrl.isBlank()) {
            baseUrl = System.getenv("MODEL_TESTER_PUBLIC_BASE_URL");
        }
        if (baseUrl == null || baseUrl.isBlank()) {
            return path;
        }
        String normalizedBaseUrl = baseUrl.endsWith("/")
                ? baseUrl.substring(0, baseUrl.length() - 1)
                : baseUrl;
        return normalizedBaseUrl + (path.startsWith("/") ? path : "/" + path);
    }

    static int imageOutputTokens(String size, int count) {
        Matcher matcher = PIXEL_SIZE.matcher(size == null ? "" : size);
        if (!matcher.find()) {
            return 16_384 * Math.max(1, count);
        }
        long width = Long.parseLong(matcher.group(1));
        long height = Long.parseLong(matcher.group(2));
        long tokens = Math.max(1L, (width * height) / 256L);
        return Math.toIntExact(Math.min(Integer.MAX_VALUE, tokens * Math.max(1, count)));
    }

    static int requestedDurationSeconds(JSONObject requestBody) {
        if (requestBody == null) {
            return 5;
        }
        Integer duration = requestBody.getInteger("duration");
        if (duration == null) {
            JSONObject parameters = requestBody.getJSONObject("parameters");
            duration = parameters == null ? null : parameters.getInteger("duration");
        }
        return Math.max(1, duration == null ? 5 : duration);
    }

    static String requestedRatio(JSONObject requestBody) {
        if (requestBody == null) {
            return "16:9";
        }
        String ratio = requestBody.getString("ratio");
        if (ratio == null || ratio.isBlank()) {
            JSONObject parameters = requestBody.getJSONObject("parameters");
            ratio = parameters == null ? null : parameters.getString("ratio");
        }
        return ratio == null || ratio.isBlank() ? "16:9" : ratio;
    }

    static String requestedResolution(JSONObject requestBody) {
        if (requestBody == null) {
            return "720p";
        }
        String resolution = requestBody.getString("resolution");
        if (resolution == null || resolution.isBlank()) {
            JSONObject parameters = requestBody.getJSONObject("parameters");
            resolution = parameters == null ? null : parameters.getString("resolution");
        }
        return resolution == null || resolution.isBlank() ? "720p" : resolution;
    }

    static boolean returnLastFrame(JSONObject requestBody) {
        return requestBody != null && requestBody.getBooleanValue("return_last_frame");
    }

    static long epochSeconds(Instant instant) {
        return instant == null ? 0L : instant.getEpochSecond();
    }

    static String isoTime(Instant instant) {
        return instant == null ? null : DateTimeFormatter.ISO_INSTANT.format(instant);
    }

    static String volcStatus(MockerMediaTaskStatus status) {
        return switch (status) {
            case QUEUED -> "queued";
            case RUNNING -> "running";
            case SUCCEEDED -> "succeeded";
            case FAILED -> "failed";
            case EXPIRED -> "expired";
        };
    }

    static String aliStatus(MockerMediaTaskStatus status) {
        return switch (status) {
            case QUEUED -> "PENDING";
            case RUNNING -> "RUNNING";
            case SUCCEEDED -> "SUCCEEDED";
            case FAILED -> "FAILED";
            case EXPIRED -> "FAILED";
        };
    }

    static JSONObject aliError(MockerMediaTask task) {
        if (task.status() != MockerMediaTaskStatus.FAILED && task.status() != MockerMediaTaskStatus.EXPIRED) {
            return null;
        }
        String code = task.status() == MockerMediaTaskStatus.EXPIRED ? "TaskExpired" : "TaskFailed";
        return JSONObject.of(
                "code", code,
                "message", task.errorMessage() == null ? code : task.errorMessage()
        );
    }

    static JSONObject protocolError(String code, String message) {
        return JSONObject.of(
                "error", JSONObject.of(
                        "code", code,
                        "message", message
                )
        );
    }

    static String lowerFormat(JSONObject requestBody, String fallback) {
        String format = requestBody == null ? null : requestBody.getString("output_format");
        if (format == null || format.isBlank()) {
            format = fallback;
        }
        return format.toLowerCase(Locale.ROOT);
    }
}

package com.prophetech.benchmark.mocker.protocol;

import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;

import java.util.Locale;

final class SpeechProtocolJson {
    private static final String MOCK_AUDIO_HEX = "49443303000000000023544954320000000f0000034d6f64656c204d6f636b6572";

    private SpeechProtocolJson() {
    }

    static JSONObject minimaxSuccess(MockCompletionPlan plan) {
        JSONObject root = new JSONObject();
        JSONObject data = new JSONObject();
        String outputFormat = outputFormat(plan.requestBody());
        data.put("audio", "url".equals(outputFormat) ? audioUrl(plan) : audioHex(plan));
        data.put("status", 2);

        root.put("data", data);
        root.put("extra_info", extraInfo(plan));
        root.put("trace_id", traceId(plan));
        root.put("base_resp", baseResp(0, ""));
        return root;
    }

    static JSONObject minimaxStreamChunk(MockCompletionPlan plan, int index, int total) {
        JSONObject root = new JSONObject();
        JSONObject data = new JSONObject();
        data.put("audio", audioHexChunk(plan, index, total));
        data.put("status", index >= total - 1 ? 2 : 1);
        root.put("data", data);
        if (index >= total - 1) {
            root.put("extra_info", extraInfo(plan));
        }
        root.put("trace_id", traceId(plan));
        root.put("base_resp", baseResp(0, ""));
        return root;
    }

    static JSONObject minimaxError(String message) {
        JSONObject root = new JSONObject();
        root.put("data", JSONObject.of("audio", "", "status", 2));
        root.put("trace_id", "");
        root.put("base_resp", baseResp(1000, message));
        return root;
    }

    static JSONObject baseResp(int statusCode, String statusMessage) {
        return JSONObject.of(
                "status_code", statusCode,
                "status_msg", statusMessage == null ? "" : statusMessage
        );
    }

    private static JSONObject extraInfo(MockCompletionPlan plan) {
        String text = text(plan.requestBody());
        String format = audioFormat(plan.requestBody());
        int sampleRate = audioSettingInt(plan.requestBody(), "sample_rate", 32_000);
        int bitrate = audioSettingInt(plan.requestBody(), "bitrate", 128_000);
        int audioLength = audioLengthMs(text);
        int audioSize = Math.max(1, audioLength * Math.max(1, bitrate / 8) / 1_000);
        return JSONObject.of(
                "audio_length", audioLength,
                "audio_sample_rate", sampleRate,
                "audio_size", audioSize,
                "bitrate", bitrate,
                "word_count", wordCount(text),
                "invisible_character_ratio", 0,
                "audio_format", format,
                "usage_characters", text.length()
        );
    }

    private static String outputFormat(JSONObject requestBody) {
        String value = requestBody == null ? null : requestBody.getString("output_format");
        if (value == null || value.isBlank()) {
            value = "hex";
        }
        value = value.trim().toLowerCase(Locale.ROOT);
        return "url".equals(value) ? "url" : "hex";
    }

    private static String audioFormat(JSONObject requestBody) {
        JSONObject audioSetting = requestBody == null ? null : requestBody.getJSONObject("audio_setting");
        String value = audioSetting == null ? null : audioSetting.getString("format");
        if (value == null || value.isBlank()) {
            value = "mp3";
        }
        return value.trim().toLowerCase(Locale.ROOT);
    }

    private static int audioSettingInt(JSONObject requestBody, String key, int fallback) {
        JSONObject audioSetting = requestBody == null ? null : requestBody.getJSONObject("audio_setting");
        Integer value = audioSetting == null ? null : audioSetting.getInteger(key);
        return value == null || value <= 0 ? fallback : value;
    }

    private static String audioUrl(MockCompletionPlan plan) {
        return MediaProtocolJson.publicAssetUrl("/media/mocker-audio.mp3");
    }

    private static String audioHex(MockCompletionPlan plan) {
        int repeat = Math.max(2, Math.min(16, text(plan.requestBody()).length() / 20 + 1));
        return MOCK_AUDIO_HEX.repeat(repeat);
    }

    private static String audioHexChunk(MockCompletionPlan plan, int index, int total) {
        String audio = audioHex(plan);
        int chunkSize = Math.max(1, (int) Math.ceil(audio.length() / (double) total));
        int from = Math.min(audio.length(), index * chunkSize);
        int to = Math.min(audio.length(), from + chunkSize);
        return audio.substring(from, to);
    }

    private static String traceId(MockCompletionPlan plan) {
        return "trace-" + plan.id();
    }

    private static int audioLengthMs(String text) {
        return Math.max(800, Math.min(120_000, Math.max(1, text.length()) * 120));
    }

    private static int wordCount(String text) {
        if (text == null || text.isBlank()) {
            return 0;
        }
        int words = 0;
        boolean inLatinWord = false;
        for (int i = 0; i < text.length(); i += 1) {
            char ch = text.charAt(i);
            if (Character.UnicodeScript.of(ch) == Character.UnicodeScript.HAN) {
                words += 1;
                inLatinWord = false;
            } else if (Character.isLetterOrDigit(ch)) {
                if (!inLatinWord) {
                    words += 1;
                    inLatinWord = true;
                }
            } else {
                inLatinWord = false;
            }
        }
        return words;
    }

    private static String text(JSONObject requestBody) {
        String text = requestBody == null ? null : requestBody.getString("text");
        return text == null || text.isBlank() ? "Model mocker generated a local speech response." : text;
    }
}

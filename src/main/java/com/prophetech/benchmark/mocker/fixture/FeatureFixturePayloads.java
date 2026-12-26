package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.HexFormat;

import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.block;
import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.object;

final class FeatureFixturePayloads {
    // 夹具只接受带 PNG 签名的小图；不读取 URL、不留图像原文。
    private static final byte[] PNG_HEADER = {(byte) 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a};
    private static final JSONObject SCHEMA = JSONObject.of("type", "object", "properties", JSONObject.of(
            "nonce", JSONObject.of("type", "string"), "ok", JSONObject.of("type", "boolean")),
            "required", JSONArray.of("nonce", "ok"), "additionalProperties", false);

    private FeatureFixturePayloads() {}

    static String schemaError(FeatureFixtureRequest req, JSONObject evidence) {
        JSONObject format;
        String path;
        JSONObject options;
        switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS -> {
                path = "response_format.json_schema";
                format = object(req.body().get("response_format"));
                options = object(format.get("json_schema"));
            }
            case OPENAI_RESPONSES -> {
                path = "text.format";
                format = object(object(req.body().get("text")).get("format"));
                options = format;
            }
            case ANTHROPIC_MESSAGES -> {
                path = "output_config.format";
                format = object(object(req.body().get("output_config")).get("format"));
                options = format;
            }
            default -> { return "model"; }
        }
        boolean schemaMatch = SCHEMA.equals(options.get("schema"));
        evidence.put("configurationPath", path);
        evidence.put("formatMatched", "json_schema".equals(format.getString("type")));
        evidence.put("schemaMatched", schemaMatch);
        if (req.protocol() != MockerProtocol.ANTHROPIC_MESSAGES) {
            boolean strict = Boolean.TRUE.equals(options.get("strict"));
            evidence.put("strict", strict);
            if (!strict || !"fixture_schema".equals(options.getString("name"))) return path;
        }
        return schemaMatch && evidence.getBooleanValue("formatMatched") ? null : path + ".schema";
    }

    static String imageError(FeatureFixtureRequest req, JSONObject evidence) {
        JSONObject picture = block(req.user().get("content"), 1);
        String path;
        String imageData;
        boolean matches;
        switch (req.protocol()) {
            case OPENAI_CHAT_COMPLETIONS -> {
                path = "messages[0].content[1].image_url.url";
                imageData = dataUri(object(picture.get("image_url")).getString("url"));
                matches = "image_url".equals(picture.getString("type"));
            }
            case OPENAI_RESPONSES -> {
                path = "input[0].content[1].image_url";
                imageData = dataUri(picture.getString("image_url"));
                matches = "input_image".equals(picture.getString("type"));
            }
            case ANTHROPIC_MESSAGES -> {
                path = "messages[0].content[1].source";
                var source = object(picture.get("source"));
                imageData = source.getString("data");
                matches = "image".equals(picture.getString("type")) && "base64".equals(source.getString("type"))
                        && "image/png".equals(source.getString("media_type"));
            }
            default -> { return "model"; }
        }
        evidence.put("imagePath", path);
        if (!matches || imageData == null || imageData.length() > 8192) return path;
        try {
            byte[] bytes = Base64.getDecoder().decode(imageData);
            if (bytes.length < PNG_HEADER.length) return path;
            for (int i = 0; i < PNG_HEADER.length; i++) if (bytes[i] != PNG_HEADER[i]) return path;
            evidence.put("mediaType", "image/png");
            evidence.put("imageBytes", bytes.length);
            evidence.put("imageSha256", sha256(bytes));
            return null;
        } catch (IllegalArgumentException e) {
            return path;
        }
    }

    static String digest(String value) { return sha256(value.getBytes(StandardCharsets.UTF_8)); }

    private static String dataUri(String value) {
        String prefix = "data:image/png;base64,";
        return value != null && value.startsWith(prefix) ? value.substring(prefix.length()) : null;
    }

    private static String sha256(byte[] value) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable.", e);
        }
    }
}

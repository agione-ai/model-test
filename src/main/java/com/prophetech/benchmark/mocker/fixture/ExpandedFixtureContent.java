package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;

import java.util.List;

import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.block;
import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.object;

final class ExpandedFixtureContent {
    private static final String IMAGE = "https://scene3.invalid/fixture.png";
    // 固定合成小文件；不读取用户文件，不发起外部请求，也不持久化媒体正文。
    private static final String DOCUMENT = "c2NlbmUzLWRvY3VtZW50";
    private static final String AUDIO = "UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQIAAACAgA==";
    private static final JSONObject SCHEMA = JSONObject.of("type", "object", "properties", JSONObject.of("result",
            JSONObject.of("type", "object", "properties", JSONObject.of("scores",
                    JSONObject.of("type", "array", "items", JSONObject.of("type", "integer"))),
                    "required", JSONArray.of("scores"), "additionalProperties", false)),
            "required", JSONArray.of("result"), "additionalProperties", false);

    private ExpandedFixtureContent() {}

    static ExpandedFixture evaluate(FeatureFixtureRequest req) {
        var part = block(req.user().get("content"), 1);
        var mode = req.protocol();
        String path = mode == MockerProtocol.OPENAI_RESPONSES ? "input[0].content[1]" : "messages[0].content[1]";
        boolean matched;
        String text = null;
        switch (req.scenario()) {
            case "expand-schema" -> {
                var format = switch (mode) {
                    case OPENAI_CHAT_COMPLETIONS -> object(object(req.body().get("response_format")).get("json_schema"));
                    case OPENAI_RESPONSES -> object(object(req.body().get("text")).get("format"));
                    default -> object(object(req.body().get("output_config")).get("format"));
                };
                path = switch (mode) {
                    case OPENAI_CHAT_COMPLETIONS -> "response_format.json_schema.schema";
                    case OPENAI_RESPONSES -> "text.format.schema";
                    default -> "output_config.format.schema";
                };
                matched = SCHEMA.equals(format.get("schema"));
                text = JSONObject.of("result", JSONObject.of("scores", JSONArray.of(1, 2))).toJSONString();
            }
            case "expand-image-url" -> matched = switch (mode) {
                case OPENAI_CHAT_COMPLETIONS -> "image_url".equals(part.getString("type")) && IMAGE.equals(object(part.get("image_url")).get("url"));
                case OPENAI_RESPONSES -> "input_image".equals(part.getString("type")) && IMAGE.equals(part.get("image_url"));
                default -> "image".equals(part.getString("type")) && "url".equals(object(part.get("source")).get("type"))
                        && IMAGE.equals(object(part.get("source")).get("url"));
            };
            case "expand-file" -> matched = switch (mode) {
                case OPENAI_CHAT_COMPLETIONS -> "file".equals(part.getString("type"))
                        && ("data:text/plain;base64," + DOCUMENT).equals(object(part.get("file")).get("file_data"));
                case OPENAI_RESPONSES -> "input_file".equals(part.getString("type")) && ("data:text/plain;base64," + DOCUMENT).equals(part.get("file_data"));
                default -> "document".equals(part.getString("type")) && "text".equals(object(part.get("source")).get("type"))
                        && "text/plain".equals(object(part.get("source")).get("media_type")) && "scene3-document".equals(object(part.get("source")).get("data"));
            };
            case "expand-audio" -> matched = "input_audio".equals(part.getString("type"))
                    && "wav".equals(object(part.get("input_audio")).get("format")) && AUDIO.equals(object(part.get("input_audio")).get("data"));
            default -> throw new IllegalArgumentException("Unsupported synthetic content case.");
        }
        return ExpandedFixture.finish(req, matched ? null : path, JSONObject.of("path", path, "matched", matched), text, List.of());
    }
}

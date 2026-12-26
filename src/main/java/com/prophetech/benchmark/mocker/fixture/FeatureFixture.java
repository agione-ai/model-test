package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.runtime.TokenUsage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.regex.Pattern;

import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.block;
import static com.prophetech.benchmark.mocker.fixture.FeatureFixtureRequest.object;

/** 功能夹具与普通 Mock 隔离，只持有合成状态与缓存键。 */
public final class FeatureFixture {
    private static final Logger LOG = LoggerFactory.getLogger(FeatureFixture.class);
    private static final Pattern CONVERSATION = Pattern.compile("conv_fixture_[a-f0-9]{32}");
    private static final Pattern RESPONSE = Pattern.compile("resp_mock-[a-f0-9]{32}");
    private static final Pattern PREFIX = Pattern.compile("feature-cache-prefix:[a-f0-9]{32}");
    private static final Pattern CACHE_KEY = Pattern.compile("feature-cache-key:[a-f0-9]{32}");
    private static final Pattern STATE_TEXT = Pattern.compile("feature-state:([a-f0-9]{32})");
    private final FeatureFixtureState state = new FeatureFixtureState();

    public record Decision(String scenario, String nonce, String text, String errorParam, TokenUsage usage,
                           String conversationKey, boolean rememberResponse, JSONObject evidence) {
        public boolean accepted() { return errorParam == null; }
    }

    public Decision evaluate(MockerProtocol protocol, JSONObject body) {
        var req = FeatureFixtureRequest.parse(protocol, body);
        if (req == null || req.scenario().startsWith("expand-")) return null;
        var evidence = new JSONObject();
        return switch (req.scenario()) {
            case "schema" -> finish(req, JSONObject.of("nonce", req.nonce(), "ok", true).toJSONString(),
                    FeatureFixturePayloads.schemaError(req, evidence), null, null, false, evidence);
            case "image" -> finish(req, "fixture-image:" + req.nonce(),
                    FeatureFixturePayloads.imageError(req, evidence), null, null, false, evidence);
            case "state-write" -> stateWrite(req, evidence);
            case "state-read" -> stateRead(req, evidence);
            case "cache", "cache-reject-key" -> cache(req, evidence);
            default -> throw new IllegalStateException("Unsupported synthetic fixture scenario.");
        };
    }

    public void remember(Decision d, String responseId) {
        if (!d.accepted()) return;
        if (d.rememberResponse()) state.remember(responseId, d.nonce());
        if (d.conversationKey() != null) state.remember(d.conversationKey(), d.nonce());
    }

    public void record(String code, String version, Decision d) {
        JSONObject data = JSONObject.of("code", code, "nonce", d.nonce(), "scenario", d.scenario(),
                "accepted", d.accepted(), "observed", d.evidence());
        if ("2023-06-01".equals(version) || "2026-10-21".equals(version)) data.put("anthropicVersion", version);
        if (d.errorParam() != null) data.put("errorParam", d.errorParam());
        LOG.info("FEATURE_FIXTURE_EVIDENCE {}", data.toJSONString());
    }

    private Decision stateWrite(FeatureFixtureRequest req, JSONObject evidence) {
        String text = "feature-state:" + req.nonce();
        if (req.protocol() != MockerProtocol.OPENAI_RESPONSES) {
            evidence.put("mode", "client_history");
            return finish(req, text, null, null, null, false, evidence);
        }
        String conversation = conversation(req.body());
        boolean hasConversation = req.body().containsKey("conversation");
        evidence.put("mode", hasConversation ? "conversation" : "previous_response_id");
        evidence.put("store", Boolean.TRUE.equals(req.body().get("store")));
        if (conversation != null) evidence.put("referenceSha256", FeatureFixturePayloads.digest(conversation));
        if (hasConversation && conversation == null) return finish(req, text, "conversation", null, null, false, evidence);
        if (!evidence.getBooleanValue("store")) return finish(req, text, "store", null, null, false, evidence);
        return finish(req, text, null, null, conversation, !hasConversation, evidence);
    }

    private Decision stateRead(FeatureFixtureRequest req, JSONObject evidence) {
        String prior = null;
        String error;
        if (req.protocol() == MockerProtocol.OPENAI_RESPONSES) {
            boolean hasConversation = req.body().containsKey("conversation");
            if (hasConversation && req.body().containsKey("previous_response_id")) {
                evidence.put("mode", "conflict");
                return finish(req, null, "previous_response_id", null, null, false, evidence);
            }
            error = hasConversation ? "conversation" : "previous_response_id";
            String id = hasConversation ? conversation(req.body()) : req.body().getString("previous_response_id");
            evidence.put("mode", error);
            evidence.put("sentPriorHistory", !req.messages().isEmpty());
            if (id != null && (hasConversation || RESPONSE.matcher(id).matches())) {
                evidence.put("referenceSha256", FeatureFixturePayloads.digest(id));
                if (req.body().get("input") instanceof String) prior = state.read(id);
            }
        } else {
            error = "messages";
            evidence.put("mode", "client_history");
            JSONObject assistant = block(req.messages(), 1);
            Object reply = assistant.get("content");
            if (reply instanceof JSONArray) reply = block(reply, 0).get("text");
            var match = STATE_TEXT.matcher(reply instanceof String text ? text : "");
            if (req.messages().size() == 3 && "assistant".equals(assistant.getString("role")) && match.matches()) {
                var first = FeatureFixtureRequest.parse(req.protocol(), JSONObject.of("messages",
                        JSONArray.of(req.messages().getFirst())));
                if (first != null && "state-write".equals(first.scenario()) && first.nonce().equals(match.group(1))) prior = first.nonce();
            }
        }
        evidence.put("resolved", prior != null);
        return finish(req, prior == null ? null : "feature-recalled:" + prior, prior == null ? error : null,
                null, null, false, evidence);
    }

    private Decision cache(FeatureFixtureRequest req, JSONObject evidence) {
        boolean anthropic = req.protocol() == MockerProtocol.ANTHROPIC_MESSAGES;
        JSONObject first = anthropic ? block(req.body().get("system"), 0) : block(req.messages(), 0);
        String prefix = first.getString(anthropic ? "text" : "content");
        String key = anthropic ? "ephemeral" : req.body().getString("prompt_cache_key");
        String param = anthropic ? "system[0].cache_control" : "prompt_cache_key";
        boolean configurationPresent = anthropic ? first.containsKey("cache_control") : req.body().containsKey("prompt_cache_key");
        boolean configurationMatched = anthropic ? "ephemeral".equals(object(first.get("cache_control")).getString("type"))
                : key != null && CACHE_KEY.matcher(key).matches();
        boolean containerMatched = anthropic ? "text".equals(first.getString("type"))
                : (req.protocol() == MockerProtocol.OPENAI_RESPONSES ? "developer" : "system").equals(first.getString("role"));
        boolean prefixMatched = prefix != null && PREFIX.matcher(prefix).matches();
        evidence.put("cacheConfigurationPresent", configurationPresent);
        evidence.put("cacheConfigurationMatched", configurationMatched);
        evidence.put("prefixContainerMatched", containerMatched);
        if (prefixMatched) evidence.put("prefixSha256", FeatureFixturePayloads.digest(prefix));
        if (configurationMatched) evidence.put("cacheKeySha256", FeatureFixturePayloads.digest(key));
        if (!configurationMatched || !containerMatched || !prefixMatched) {
            return finish(req, null, param, null, null, false, evidence);
        }
        // 对照只在确实拿到合成键后模拟明确拒绝，避免把中途丢失误判成上游不支持。
        if (!anthropic && "cache-reject-key".equals(req.scenario())) {
            evidence.put("syntheticKeyRejection", true);
            return finish(req, null, param, null, null, false, evidence);
        }
        boolean hit = state.cacheHit(req.protocol().name() + ':' + key + ':' + prefix);
        evidence.put("simulatedCacheHit", hit);
        return finish(req, "feature-cache:" + req.nonce(), null, new TokenUsage(160, hit ? 128 : 0, 16,
                anthropic && !hit ? 128 : 0), null, false, evidence);
    }

    private static String conversation(JSONObject body) {
        Object value = body.get("conversation");
        String id = value instanceof String text ? text : object(value).getString("id");
        return id != null && CONVERSATION.matcher(id).matches() ? id : null;
    }

    private static Decision finish(FeatureFixtureRequest req, String text, String error, TokenUsage usage,
                                   String conversation, boolean rememberResponse, JSONObject evidence) {
        return new Decision(req.scenario(), req.nonce(), text, error, usage == null ? new TokenUsage(64, 0, 16) : usage,
                conversation, rememberResponse, evidence);
    }
}

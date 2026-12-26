package com.prophetech.benchmark.mocker.fixture;

import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicLong;

import static org.assertj.core.api.Assertions.assertThat;

class FeatureFixtureTest {
    private static final String NONCE = "1234567890abcdef1234567890abcdef";
    private static final String NEXT = "00000000000000000000000000000001";
    private static final String ID = "resp_mock-" + NONCE;

    @Test
    void requiresExistingStateAndDoesNotRecoverFromTheFollowupPrompt() {
        var f = new FeatureFixture();
        var start = f.evaluate(MockerProtocol.OPENAI_RESPONSES,
                JSONObject.of("input", "feature-fixture:state-write:" + NONCE, "store", true));
        var request = JSONObject.of("input", "feature-fixture:state-read:" + NEXT, "previous_response_id", ID);
        assertThat(f.evaluate(MockerProtocol.OPENAI_RESPONSES, request).errorParam()).isEqualTo("previous_response_id");
        f.remember(start, ID);
        assertThat(f.evaluate(MockerProtocol.OPENAI_RESPONSES, request).text()).isEqualTo("feature-recalled:" + NONCE);
        request.put("conversation", "conv_fixture_" + NEXT);
        assertThat(f.evaluate(MockerProtocol.OPENAI_RESPONSES, request).errorParam()).isEqualTo("previous_response_id");
    }

    @Test
    void simulatedCacheSeparatesWarmReadsAndCreation() {
        var f = new FeatureFixture();
        var prefix = JSONObject.of("type", "text", "text", "feature-cache-prefix:" + NONCE,
                "cache_control", JSONObject.of("type", "ephemeral"));
        var request = JSONObject.of("system", JSONArray.of(prefix), "messages", JSONArray.of(
                JSONObject.of("role", "user", "content", "feature-fixture:cache:" + NEXT)));
        var cold = f.evaluate(MockerProtocol.ANTHROPIC_MESSAGES, request).usage();
        assertThat(cold.cacheCreationTokens()).isEqualTo(128);
        assertThat(cold.cacheTokens()).isZero();
        assertThat(cold.uncachedInputTokens()).isEqualTo(32);
        var warm = f.evaluate(MockerProtocol.ANTHROPIC_MESSAGES, request).usage();
        assertThat(warm.cacheCreationTokens()).isZero();
        assertThat(warm.cacheTokens()).isEqualTo(128);
        prefix.put("text", "feature-cache-prefix:" + NEXT);
        assertThat(f.evaluate(MockerProtocol.ANTHROPIC_MESSAGES, request).usage().cacheTokens()).isZero();
    }

    @Test
    void boundsStateAndExpiresBothKindsOfEntries() {
        var time = new AtomicLong(0);
        var state = new FeatureFixtureState(time::get, 10, 1);
        state.remember("a", "first");
        state.remember("b", "second");
        assertThat(state.read("a")).isNull();
        assertThat(state.read("b")).isEqualTo("second");
        assertThat(state.cacheHit("a")).isFalse();
        assertThat(state.cacheHit("a")).isTrue();
        time.set(10);
        assertThat(state.read("b")).isNull();
        assertThat(state.cacheHit("a")).isFalse();
    }

    @Test
    void attributesMissingCacheKeyWithoutDiscardingPrefixEvidence() {
        var prefix = "feature-cache-prefix:" + NONCE;
        var f = new FeatureFixture();
        var request = JSONObject.of("messages", JSONArray.of(JSONObject.of("role", "system", "content", prefix),
                JSONObject.of("role", "user", "content", "feature-fixture:cache:" + NEXT)));
        var rejected = f.evaluate(MockerProtocol.OPENAI_CHAT_COMPLETIONS, request);
        assertThat(rejected.errorParam()).isEqualTo("prompt_cache_key");
        assertThat(rejected.evidence()).containsEntry("cacheConfigurationPresent", false)
                .containsEntry("prefixContainerMatched", true)
                .containsEntry("prefixSha256", FeatureFixturePayloads.digest(prefix))
                .doesNotContainKey("cacheKeySha256");
    }

    @Test
    void syntheticRejectionRequiresReceivingTheKey() {
        var key = "feature-cache-key:" + NONCE;
        var fixture = new FeatureFixture();
        var request = JSONObject.of("input", JSONArray.of(
                JSONObject.of("role", "developer", "content", "feature-cache-prefix:" + NONCE),
                JSONObject.of("role", "user", "content", "feature-fixture:cache-reject-key:" + NEXT)));
        var absent = fixture.evaluate(MockerProtocol.OPENAI_RESPONSES, request);
        assertThat(absent.evidence()).containsEntry("cacheConfigurationPresent", false)
                .doesNotContainKey("syntheticKeyRejection");
        request.put("prompt_cache_key", key);
        var refused = fixture.evaluate(MockerProtocol.OPENAI_RESPONSES, request);
        assertThat(refused.accepted()).isFalse();
        assertThat(refused.errorParam()).isEqualTo("prompt_cache_key");
        assertThat(refused.evidence()).containsEntry("syntheticKeyRejection", true)
                .containsEntry("cacheKeySha256", FeatureFixturePayloads.digest(key))
                .doesNotContainKey("simulatedCacheHit");
    }
}

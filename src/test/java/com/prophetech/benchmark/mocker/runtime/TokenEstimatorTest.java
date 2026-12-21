package com.prophetech.benchmark.mocker.runtime;

import com.alibaba.fastjson2.JSONObject;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TokenEstimatorTest {
    @Test
    void cacheHitProbabilityIsNinetyFivePercent() {
        assertEquals(95, TokenEstimator.CACHE_HIT_PERCENT);
    }

    @Test
    void estimateCacheTokensReturnsEightyToNinetyPercentOnHit() {
        TokenEstimator estimator = new FixedCacheHitEstimator(true, 85);

        assertEquals(1_700, estimator.estimateCacheTokens(new JSONObject(), 2_000));
        assertEquals(9, estimator.estimateCacheTokens(new JSONObject(), 10));
    }

    @Test
    void estimateCacheTokensReturnsZeroOnMiss() {
        TokenEstimator estimator = new FixedCacheHitEstimator(false, 85);

        assertEquals(0, estimator.estimateCacheTokens(new JSONObject(), 2_006));
    }

    @Test
    void estimateCachedInputTokensBoundsRatioBetweenEightyAndNinetyPercent() {
        TokenEstimator estimator = new TokenEstimator();

        int minCachedTokens = estimator.estimateCachedInputTokens(1_000, 70);
        int maxCachedTokens = estimator.estimateCachedInputTokens(1_000, 95);

        assertEquals(800, minCachedTokens);
        assertEquals(900, maxCachedTokens);
        assertTrue(estimator.estimateCachedInputTokens(1, 80) > 0);
    }

    private static class FixedCacheHitEstimator extends TokenEstimator {
        private final boolean hit;
        private final int percent;

        private FixedCacheHitEstimator(boolean hit, int percent) {
            this.hit = hit;
            this.percent = percent;
        }

        @Override
        boolean cacheHit() {
            return hit;
        }

        @Override
        int cacheTokenPercent() {
            return percent;
        }
    }
}

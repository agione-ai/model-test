package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.model.DistributionBucket;
import com.prophetech.benchmark.mocker.model.DistributionOutcome;
import com.prophetech.benchmark.mocker.model.SampledValue;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

@Component
public class DistributionSampler {

    public SampledValue sample(List<DistributionBucket> buckets) {
        int totalWeight = buckets.stream().mapToInt(DistributionBucket::weight).sum();
        if (totalWeight <= 0) {
            throw new IllegalArgumentException("Distribution weight must be greater than zero.");
        }
        int cursor = ThreadLocalRandom.current().nextInt(totalWeight);
        for (DistributionBucket bucket : buckets) {
            cursor -= bucket.weight();
            if (cursor < 0) {
                long value = nextLongInclusive(bucket.min(), bucket.max());
                return new SampledValue(value, bucket.outcome() == DistributionOutcome.ERROR);
            }
        }
        DistributionBucket fallback = buckets.getLast();
        return new SampledValue(nextLongInclusive(fallback.min(), fallback.max()), fallback.outcome() == DistributionOutcome.ERROR);
    }

    private long nextLongInclusive(long min, long max) {
        if (max <= min) {
            return min;
        }
        return ThreadLocalRandom.current().nextLong(min, max + 1);
    }
}

package com.prophetech.benchmark.mocker.model;

import java.util.List;

public record ModelMockerConfig(
        String code,
        String name,
        MockerProtocol protocol,
        String model,
        AccessKeyMode accessKeyMode,
        List<String> accessKeys,
        List<DistributionBucket> firstTokenLatency,
        List<DistributionBucket> completionLatency,
        List<DistributionBucket> outputTokens,
        StreamPacingMode streamPacingMode,
        long minChunkIntervalMs,
        long maxChunkIntervalMs,
        String samplePath,
        boolean enabled
) {
}

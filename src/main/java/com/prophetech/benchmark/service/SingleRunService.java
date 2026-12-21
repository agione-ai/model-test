package com.prophetech.benchmark.service;

import com.prophetech.benchmark.client.AnthropicCompatibleClient;
import com.prophetech.benchmark.client.RequestProgressListener;
import com.prophetech.benchmark.config.BenchmarkConfig;
import com.prophetech.benchmark.model.RequestMetrics;
import org.springframework.stereotype.Service;

@Service
public class SingleRunService {

    public RequestMetrics run(AnthropicCompatibleClient client, BenchmarkConfig.Defaults config, int requestIndex) {
        return client.execute("single", requestIndex, config);
    }

    public RequestMetrics run(AnthropicCompatibleClient client, BenchmarkConfig.Defaults config, int requestIndex, RequestProgressListener listener) {
        return client.execute("single", requestIndex, config, listener);
    }
}

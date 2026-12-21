package com.prophetech.benchmark.service;

import com.prophetech.benchmark.client.AnthropicCompatibleClient;
import com.prophetech.benchmark.config.BenchmarkConfig;
import com.prophetech.benchmark.model.BenchmarkSummary;
import com.prophetech.benchmark.model.RequestMetrics;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

@Service
public class ConcurrentRunService {

    public BenchmarkSummary run(AnthropicCompatibleClient client, BenchmarkConfig.Defaults config, int concurrency) {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<RequestMetrics>> futures = new ArrayList<>();
            for (int i = 1; i <= concurrency; i++) {
                int requestIndex = i;
                futures.add(executor.submit(() -> client.execute("concurrent", requestIndex, config)));
            }

            List<RequestMetrics> details = new ArrayList<>();
            for (Future<RequestMetrics> future : futures) {
                details.add(future.get());
            }

            return BenchmarkSummary.from("concurrent", details.getFirst().endpointName(), details);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Concurrent benchmark interrupted", e);
        } catch (ExecutionException e) {
            throw new IllegalStateException("Concurrent benchmark failed", e);
        }
    }
}

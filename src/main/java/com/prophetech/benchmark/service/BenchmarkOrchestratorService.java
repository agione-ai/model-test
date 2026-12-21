package com.prophetech.benchmark.service;

import com.prophetech.benchmark.client.AnthropicCompatibleClient;
import com.prophetech.benchmark.config.BenchmarkConfig;
import com.prophetech.benchmark.model.BenchmarkSummary;
import com.prophetech.benchmark.model.RequestMetrics;
import com.prophetech.benchmark.model.dto.BenchmarkRequestDto;
import com.prophetech.benchmark.model.dto.BenchmarkResultDto;
import com.prophetech.benchmark.model.dto.ConcurrentComparisonDto;
import com.prophetech.benchmark.model.dto.SingleComparisonDto;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

@Service
public class BenchmarkOrchestratorService {

    private final SingleRunService singleRunService;
    private final ConcurrentRunService concurrentRunService;
    private final CsvReportService csvReportService;

    public BenchmarkOrchestratorService(
            SingleRunService singleRunService,
            ConcurrentRunService concurrentRunService,
            CsvReportService csvReportService
    ) {
        this.singleRunService = singleRunService;
        this.concurrentRunService = concurrentRunService;
        this.csvReportService = csvReportService;
    }

    public BenchmarkResultDto run(String taskId, BenchmarkRequestDto request, BenchmarkTaskService taskService) throws IOException {
        BenchmarkConfig.Defaults runtimeConfig = toDefaults(request, taskId);

        try (AnthropicCompatibleClient clientA = AnthropicCompatibleClient.forEndpoint(runtimeConfig.endpointA(), runtimeConfig, false);
             AnthropicCompatibleClient clientB = AnthropicCompatibleClient.forEndpoint(runtimeConfig.endpointB(), runtimeConfig, false);
             AnthropicCompatibleClient concurrentClientA = AnthropicCompatibleClient.forEndpoint(runtimeConfig.endpointA(), runtimeConfig, true);
             AnthropicCompatibleClient concurrentClientB = AnthropicCompatibleClient.forEndpoint(runtimeConfig.endpointB(), runtimeConfig, true)) {

            RequestMetrics singleA = singleRunService.run(clientA, runtimeConfig, 1, (endpoint, metrics) -> taskService.publishCompareProgress(taskId, "endpointA", metrics));
            taskService.updateComparePartialResult(taskId, singleA, null);
            RequestMetrics singleB = singleRunService.run(clientB, runtimeConfig, 1, (endpoint, metrics) -> taskService.publishCompareProgress(taskId, "endpointB", metrics));
            taskService.updateComparePartialResult(taskId, singleA, singleB);
            BenchmarkSummary concurrentA = concurrentRunService.run(concurrentClientA, runtimeConfig, runtimeConfig.concurrency());
            BenchmarkSummary concurrentB = concurrentRunService.run(concurrentClientB, runtimeConfig, runtimeConfig.concurrency());
            csvReportService.write(runtimeConfig.outputCsvPath(), List.of(singleA, singleB), List.of(concurrentA, concurrentB));

            return new BenchmarkResultDto(
                    "COMPARE",
                    new SingleComparisonDto(singleA, singleB),
                    new ConcurrentComparisonDto(concurrentA, concurrentB),
                    null,
                    "/api/benchmarks/" + taskId + "/csv"
            );
        }
    }

    private BenchmarkConfig.Defaults toDefaults(BenchmarkRequestDto request, String taskId) {
        return new BenchmarkConfig.Defaults(
                new BenchmarkConfig.EndpointConfig(
                        request.endpointA().name(),
                        request.endpointA().baseUrl(),
                        request.endpointA().apiKey(),
                        request.endpointA().model(),
                        request.endpointA().protocol(),
                        request.endpointA().authMode(),
                        request.endpointA().requestPath(),
                        request.endpointA().requestHeaders(),
                        request.endpointA().requestBody()
                ),
                new BenchmarkConfig.EndpointConfig(
                        request.endpointB().name(),
                        request.endpointB().baseUrl(),
                        request.endpointB().apiKey(),
                        request.endpointB().model(),
                        request.endpointB().protocol(),
                        request.endpointB().authMode(),
                        request.endpointB().requestPath(),
                        request.endpointB().requestHeaders(),
                        request.endpointB().requestBody()
                ),
                request.prompt(),
                request.maxTokens(),
                request.concurrency(),
                Duration.ofSeconds(request.connectTimeoutSeconds()),
                Duration.ofSeconds(request.readTimeoutSeconds()),
                Duration.ofSeconds(request.writeTimeoutSeconds()),
                Path.of("reports", taskId + ".csv")
        );
    }
}

package com.prophetech.benchmark.service;

import com.prophetech.benchmark.client.AnthropicCompatibleClient;
import com.prophetech.benchmark.config.BenchmarkConfig;
import com.prophetech.benchmark.model.RequestMetrics;
import com.prophetech.benchmark.model.dto.InspectionRequestDto;
import com.prophetech.benchmark.model.dto.InspectionResultDto;
import com.prophetech.benchmark.persistence.entity.ModelRegistryEntity;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;

@Service
public class InspectionOrchestratorService {
    private final ModelRegistryService modelRegistryService;
    private final SingleRunService singleRunService;
    private final CsvReportService csvReportService;

    public InspectionOrchestratorService(ModelRegistryService modelRegistryService, SingleRunService singleRunService, CsvReportService csvReportService) {
        this.modelRegistryService = modelRegistryService;
        this.singleRunService = singleRunService;
        this.csvReportService = csvReportService;
    }

    public InspectionResultDto run(String taskId, InspectionRequestDto request, BenchmarkTaskService taskService) throws IOException {
        List<ModelRegistryEntity> models = modelRegistryService.findEnabledByIds(request.modelIds());
        if (models.isEmpty()) {
            throw new IllegalArgumentException("没有可巡检的启用模型");
        }
        List<RequestMetrics> items = new ArrayList<>();
        Semaphore parallelism = new Semaphore(Math.max(1, request.maxParallelism()));
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<RequestMetrics>> futures = models.stream().map(model -> executor.submit(() -> {
                parallelism.acquire();
                try {
                    return runSingleModel(taskId, request, model, taskService);
                } finally {
                    parallelism.release();
                }
            })).toList();
            for (Future<RequestMetrics> future : futures) {
                try {
                    RequestMetrics metrics = future.get();
                    items.add(metrics);
                    taskService.trackInspectionCompleted(taskId, metrics);
                    taskService.publishInspectionCompleted(taskId, metrics);
                } catch (Exception e) {
                    throw new IllegalStateException("巡检执行失败", e);
                }
            }
        }
        csvReportService.writeInspection(Path.of("reports", taskId + ".csv"), items);
        long successCount = items.stream().filter(RequestMetrics::success).count();
        return new InspectionResultDto(items.size(), (int) successCount, items.size() - (int) successCount, items);
    }

    private RequestMetrics runSingleModel(String taskId, InspectionRequestDto request, ModelRegistryEntity model, BenchmarkTaskService taskService) {
        BenchmarkConfig.Defaults runtimeConfig = new BenchmarkConfig.Defaults(
                toEndpointConfig(model),
                toEndpointConfig(model),
                request.prompt(),
                request.maxTokens(),
                1,
                Duration.ofSeconds(request.connectTimeoutSeconds()),
                Duration.ofSeconds(request.readTimeoutSeconds()),
                Duration.ofSeconds(request.writeTimeoutSeconds()),
                Path.of("reports", taskId + ".csv")
        );
        taskService.trackInspectionQueued(taskId, model.getName());
        taskService.publishInspectionQueued(taskId, model.getName());
        try (AnthropicCompatibleClient client = AnthropicCompatibleClient.forEndpoint(runtimeConfig.endpointA(), runtimeConfig, false)) {
            taskService.trackInspectionStarted(taskId, model.getName());
            taskService.publishInspectionStarted(taskId, model.getName());
            return singleRunService.run(client, runtimeConfig, 1, (endpoint, metrics) -> {
                taskService.trackInspectionProgress(taskId, metrics);
                taskService.publishInspectionProgress(taskId, metrics);
            });
        }
    }

    private BenchmarkConfig.EndpointConfig toEndpointConfig(ModelRegistryEntity model) {
        return new BenchmarkConfig.EndpointConfig(
                model.getName(),
                model.getBaseUrl(),
                modelRegistryService.decryptApiKey(model),
                model.getModel(),
                model.getProtocol(),
                model.getAuthMode(),
                model.getRequestPath(),
                model.getRequestHeaders(),
                model.getRequestBody()
        );
    }
}

package com.prophetech.benchmark.controller;

import com.prophetech.benchmark.common.ResponseMessage;
import com.prophetech.benchmark.model.dto.*;
import com.prophetech.benchmark.service.BenchmarkTaskService;
import com.prophetech.benchmark.service.ModelRegistryService;
import jakarta.validation.Valid;
import org.springframework.core.io.PathResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.nio.file.Path;
import java.util.List;

@RestController
@RequestMapping("/api")
public class BenchmarkController {

    private final BenchmarkTaskService taskService;
    private final ModelRegistryService modelRegistryService;

    public BenchmarkController(BenchmarkTaskService taskService, ModelRegistryService modelRegistryService) {
        this.taskService = taskService;
        this.modelRegistryService = modelRegistryService;
    }

    @PostMapping("/benchmarks")
    public ResponseMessage<BenchmarkTaskResponseDto> createTask(@Valid @RequestBody BenchmarkRequestDto request) {
        return ResponseMessage.success(taskService.createTask(request));
    }

    @PostMapping("/inspections")
    public ResponseMessage<BenchmarkTaskResponseDto> createInspectionTask(@Valid @RequestBody InspectionRequestDto request) {
        return ResponseMessage.success(taskService.createInspectionTask(request));
    }

    @GetMapping("/benchmarks/{taskId}")
    public ResponseMessage<BenchmarkTaskResponseDto> task(@PathVariable String taskId) {
        return ResponseMessage.success(taskService.getTask(taskId));
    }

    @GetMapping(path = "/benchmarks/{taskId}/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter taskEvents(@PathVariable String taskId) {
        return taskService.subscribe(taskId);
    }

    @GetMapping("/benchmarks/history")
    public ResponseMessage<List<TaskHistoryItemDto>> history() {
        return ResponseMessage.success(taskService.history());
    }

    @GetMapping("/benchmarks/{taskId}/csv")
    public ResponseEntity<Resource> downloadCsv(@PathVariable String taskId) {
        Path path = taskService.csvPath(taskId);
        Resource resource = new PathResource(path);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + path.getFileName() + "\"")
                .contentType(MediaType.parseMediaType("text/csv"))
                .body(resource);
    }

    @GetMapping("/models")
    public ResponseMessage<List<ModelRegistryItemDto>> models() {
        return ResponseMessage.success(modelRegistryService.list());
    }

    @PostMapping("/models")
    public ResponseMessage<ModelRegistryItemDto> createModel(@Valid @RequestBody ModelRegistryUpsertRequestDto request) {
        return ResponseMessage.success(modelRegistryService.create(request));
    }

    @PutMapping("/models/{modelId}")
    public ResponseMessage<ModelRegistryItemDto> updateModel(@PathVariable String modelId, @Valid @RequestBody ModelRegistryUpsertRequestDto request) {
        return ResponseMessage.success(modelRegistryService.update(modelId, request));
    }

    @DeleteMapping("/models/{modelId}")
    public ResponseMessage<Void> deleteModel(@PathVariable String modelId) {
        modelRegistryService.delete(modelId);
        return ResponseMessage.success(null);
    }
}

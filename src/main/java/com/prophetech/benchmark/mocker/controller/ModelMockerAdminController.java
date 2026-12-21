package com.prophetech.benchmark.mocker.controller;

import com.prophetech.benchmark.common.ResponseMessage;
import com.prophetech.benchmark.mocker.dto.ModelMockerItemDto;
import com.prophetech.benchmark.mocker.dto.ModelMockerUpsertRequestDto;
import com.prophetech.benchmark.mocker.service.ModelMockerService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/mockers")
public class ModelMockerAdminController {
    private final ModelMockerService service;

    public ModelMockerAdminController(ModelMockerService service) {
        this.service = service;
    }

    @GetMapping
    public ResponseMessage<List<ModelMockerItemDto>> list() {
        return ResponseMessage.success(service.list());
    }

    @PostMapping
    public ResponseMessage<ModelMockerItemDto> create(@Valid @RequestBody ModelMockerUpsertRequestDto request) {
        return ResponseMessage.success(service.create(request));
    }

    @PutMapping("/{code}")
    public ResponseMessage<ModelMockerItemDto> update(@PathVariable String code, @Valid @RequestBody ModelMockerUpsertRequestDto request) {
        return ResponseMessage.success(service.update(code, request));
    }

    @DeleteMapping("/{code}")
    public ResponseMessage<Void> delete(@PathVariable String code) {
        service.delete(code);
        return ResponseMessage.success(null);
    }
}

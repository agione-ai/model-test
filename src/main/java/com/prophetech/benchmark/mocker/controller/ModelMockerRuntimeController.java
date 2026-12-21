package com.prophetech.benchmark.mocker.controller;

import com.prophetech.benchmark.mocker.runtime.ModelMockerRuntimeService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
@RequestMapping("/mocker")
public class ModelMockerRuntimeController {
    private final ModelMockerRuntimeService runtimeService;

    public ModelMockerRuntimeController(ModelMockerRuntimeService runtimeService) {
        this.runtimeService = runtimeService;
    }

    @RequestMapping(value = "/{mockerCode}/**", method = {RequestMethod.POST, RequestMethod.GET})
    public ResponseEntity<StreamingResponseBody> handle(
            @PathVariable String mockerCode,
            @RequestBody(required = false) String requestBody,
            HttpServletRequest request
    ) {
        return runtimeService.handle(mockerCode, requestBody, request);
    }
}

package com.prophetech.benchmark.mocker.controller;

import com.prophetech.benchmark.mocker.fixture.ToolFixtureContract;
import com.prophetech.benchmark.mocker.runtime.ModelMockerRuntimeService;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@RestController
@RequestMapping("/mocker")
public class ModelMockerRuntimeController {
    private final ModelMockerRuntimeService runtimeService;

    public ModelMockerRuntimeController(ModelMockerRuntimeService runtimeService) {
        this.runtimeService = runtimeService;
    }

    @PostMapping({"/{mockerCode:93001}/v1/chat/completions", "/{mockerCode:93002}/v1/responses",
            "/{mockerCode:93003}/v1/messages"})
    public ResponseEntity<StreamingResponseBody> toolFixture(@PathVariable String mockerCode, HttpServletRequest request)
            throws IOException {
        // 夹具绕过 JSON 消息转换器，避免转换器在采集前丢掉显式 null。
        int limit = ToolFixtureContract.MAX_BODY_BYTES;
        byte[] bytes = request.getInputStream().readNBytes(limit + 1);
        String body = bytes.length <= limit ? new String(bytes, StandardCharsets.UTF_8) : null;
        return runtimeService.handle(mockerCode, body, request);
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

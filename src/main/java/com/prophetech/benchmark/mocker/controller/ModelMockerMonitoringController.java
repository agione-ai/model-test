package com.prophetech.benchmark.mocker.controller;

import com.prophetech.benchmark.common.ResponseMessage;
import com.prophetech.benchmark.mocker.monitoring.MockerMonitoringService;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMonitoringOverviewDto;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/mocker-monitor")
public class ModelMockerMonitoringController {
    private final MockerMonitoringService monitoringService;

    public ModelMockerMonitoringController(MockerMonitoringService monitoringService) {
        this.monitoringService = monitoringService;
    }

    @GetMapping("/overview")
    public ResponseMessage<MockerMonitoringOverviewDto> overview(
            @RequestParam(defaultValue = "30") int minutes,
            @RequestParam(required = false) String platform,
            @RequestParam(required = false) String model,
            @RequestParam(required = false) String accessKeyFingerprint
    ) {
        return ResponseMessage.success(monitoringService.overview(minutes, platform, model, accessKeyFingerprint));
    }
}

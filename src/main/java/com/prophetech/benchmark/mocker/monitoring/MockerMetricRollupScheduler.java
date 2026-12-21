package com.prophetech.benchmark.mocker.monitoring;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class MockerMetricRollupScheduler {
    private final MockerMonitoringService monitoringService;

    public MockerMetricRollupScheduler(MockerMonitoringService monitoringService) {
        this.monitoringService = monitoringService;
    }

    @Scheduled(fixedDelay = 60_000)
    public void flushClosedBuckets() {
        monitoringService.flushClosedBuckets();
    }

    @Scheduled(cron = "0 10 * * * *")
    public void cleanupExpiredRollups() {
        monitoringService.cleanupExpiredRollups();
    }
}

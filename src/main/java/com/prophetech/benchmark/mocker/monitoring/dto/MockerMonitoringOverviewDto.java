package com.prophetech.benchmark.mocker.monitoring.dto;

import java.util.List;

public record MockerMonitoringOverviewDto(
        String generatedAt,
        int rangeMinutes,
        MockerMetricTotalsDto totals,
        List<MockerMetricTimeseriesPointDto> timeseries,
        List<MockerMetricDimensionDto> modelRanking,
        List<MockerMetricDimensionDto> accessKeyRanking,
        List<MockerMetricDimensionDto> platformRanking,
        List<MockerMetricDimensionDto> protocolRanking,
        List<MockerLiveEventDto> liveEvents
) {
}

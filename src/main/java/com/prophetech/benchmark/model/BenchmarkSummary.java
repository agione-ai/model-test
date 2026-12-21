package com.prophetech.benchmark.model;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public record BenchmarkSummary(
        String scenario,
        String endpointName,
        int totalCount,
        int successCount,
        int failureCount,
        Stats connectionStats,
        Stats ttftStats,
        Stats totalStats,
        Stats inputTokenStats,
        Stats outputTokenStats,
        long totalOutputTokens,
        double averageOutputTokens,
        double outputTokensPerSecond,
        List<RequestMetrics> details,
        Map<String, Long> errorSummary
) {

    public static BenchmarkSummary from(String scenario, String endpointName, List<RequestMetrics> details) {
        List<RequestMetrics> successful = details.stream().filter(RequestMetrics::success).toList();
        List<Long> outputTokenValues = successful.stream().map(RequestMetrics::outputTokens).map(Integer::longValue).toList();
        List<Long> totalTimeValues = successful.stream().map(RequestMetrics::totalTimeMs).toList();
        long totalOutputTokens = outputTokenValues.stream().mapToLong(Long::longValue).sum();
        long totalTimeMs = totalTimeValues.stream().mapToLong(Long::longValue).sum();

        return new BenchmarkSummary(
                scenario,
                endpointName,
                details.size(),
                successful.size(),
                details.size() - successful.size(),
                Stats.ofNullableLong(successful.stream().map(RequestMetrics::connectionTimeMs).toList()),
                Stats.ofLong(successful.stream().mapToLong(RequestMetrics::ttftMs).boxed().toList()),
                Stats.ofLong(totalTimeValues),
                Stats.ofLong(successful.stream().map(RequestMetrics::inputTokens).map(Integer::longValue).toList()),
                Stats.ofLong(outputTokenValues),
                totalOutputTokens,
                outputTokenValues.stream().mapToLong(Long::longValue).average().orElse(0),
                totalTimeMs == 0 ? 0 : totalOutputTokens / (totalTimeMs / 1000.0),
                details,
                details.stream()
                        .filter(m -> !m.success())
                        .collect(Collectors.groupingBy(RequestMetrics::errorMessage, Collectors.counting()))
        );
    }

    public record Stats(double min, double avg, double p50, double p95, double max) {

        public static Stats ofLong(List<Long> values) {
            if (values == null || values.isEmpty()) {
                return new Stats(0, 0, 0, 0, 0);
            }
            List<Long> sorted = new ArrayList<>(values);
            sorted.sort(Comparator.naturalOrder());
            return new Stats(sorted.getFirst(), average(sorted), percentile(sorted, 50), percentile(sorted, 95), sorted.getLast());
        }

        public static Stats ofNullableLong(List<Long> values) {
            return ofLong(values.stream().filter(v -> v != null).toList());
        }

        private static double average(List<Long> values) {
            return values.stream().mapToLong(Long::longValue).average().orElse(0);
        }

        private static double percentile(List<Long> values, int p) {
            if (values.isEmpty()) {
                return 0;
            }
            int index = (int) Math.ceil((p / 100.0) * values.size()) - 1;
            index = Math.max(0, Math.min(index, values.size() - 1));
            return values.get(index);
        }
    }
}

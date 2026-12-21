package com.prophetech.benchmark.service;

import com.prophetech.benchmark.model.BenchmarkSummary;
import com.prophetech.benchmark.model.RequestMetrics;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Service
public class CsvReportService {
    private final InspectionFailureClassifier inspectionFailureClassifier;

    public CsvReportService(InspectionFailureClassifier inspectionFailureClassifier) {
        this.inspectionFailureClassifier = inspectionFailureClassifier;
    }

    public Path write(Path outputPath, List<RequestMetrics> singleMetrics, List<BenchmarkSummary> summaries) throws IOException {
        List<String> lines = new ArrayList<>();
        lines.add(header());
        for (RequestMetrics metric : singleMetrics) {
            lines.add(toDetailLine(metric));
        }
        for (BenchmarkSummary summary : summaries) {
            for (RequestMetrics metric : summary.details()) {
                lines.add(toDetailLine(metric));
            }
            lines.add(toSummaryLine(summary, "connection", summary.connectionStats()));
            lines.add(toSummaryLine(summary, "ttft", summary.ttftStats()));
            lines.add(toSummaryLine(summary, "total", summary.totalStats()));
            lines.add(toSummaryLine(summary, "inputTokens", summary.inputTokenStats()));
            lines.add(toSummaryLine(summary, "outputTokens", summary.outputTokenStats()));
        }
        Files.write(outputPath, lines);
        return outputPath;
    }

    public Path writeInspection(Path outputPath, List<RequestMetrics> items) throws IOException {
        List<String> lines = new ArrayList<>();
        lines.add(header());
        for (RequestMetrics item : items) {
            lines.add(toDetailLine(item));
        }
        lines.add("");
        lines.add("failureCategory,count");
        for (Map.Entry<String, Long> entry : summarizeInspectionFailures(items).entrySet()) {
            lines.add(String.join(",", escape(entry.getKey()), String.valueOf(entry.getValue())));
        }
        Files.write(outputPath, lines);
        return outputPath;
    }

    private Map<String, Long> summarizeInspectionFailures(List<RequestMetrics> items) {
        return items.stream()
                .filter(item -> !item.success())
                .collect(Collectors.groupingBy(inspectionFailureClassifier::classify, Collectors.counting()))
                .entrySet()
                .stream()
                .sorted(Map.Entry.comparingByKey(Comparator.naturalOrder()))
                .collect(Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue, (a, b) -> a, java.util.LinkedHashMap::new));
    }

    private String header() {
        return "scenario,endpointName,requestIndex,success,connectionReused,connectionTimeMs,ttftMs,totalTimeMs,inputTokens,outputTokens,errorMessage,requestStartedAt,firstTokenAt,finishedAt,httpStatusCode,errorCode,errorBodyPreview,rawOutputPreview,avg,p50,p95,max";
    }

    private String toDetailLine(RequestMetrics metric) {
        return String.join(",",
                escape(metric.scenario()),
                escape(metric.endpointName()),
                String.valueOf(metric.requestIndex()),
                String.valueOf(metric.success()),
                String.valueOf(metric.connectionReused()),
                metric.connectionTimeMs() == null ? "" : String.valueOf(metric.connectionTimeMs()),
                String.valueOf(metric.ttftMs()),
                String.valueOf(metric.totalTimeMs()),
                String.valueOf(metric.inputTokens()),
                String.valueOf(metric.outputTokens()),
                escape(metric.errorMessage()),
                escape(metric.requestStartedAt()),
                escape(metric.firstTokenAt()),
                escape(metric.finishedAt()),
                metric.httpStatusCode() == null ? "" : String.valueOf(metric.httpStatusCode()),
                escape(metric.errorCode()),
                escape(metric.errorBodyPreview()),
                escape(metric.rawOutputPreview()),
                "",
                "",
                "",
                ""
        );
    }

    private String toSummaryLine(BenchmarkSummary summary, String metricName, BenchmarkSummary.Stats stats) {
        return String.join(",",
                escape(summary.scenario() + "-summary-" + metricName),
                escape(summary.endpointName()),
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                escape(summary.failureCount() == 0 ? "" : summary.errorSummary().toString()),
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                String.valueOf(stats.avg()),
                String.valueOf(stats.p50()),
                String.valueOf(stats.p95()),
                String.valueOf(stats.max())
        );
    }

    private String escape(String value) {
        if (value == null) {
            return "";
        }
        String escaped = value.replace("\"", "\"\"");
        if (escaped.contains(",") || escaped.contains("\n")) {
            return '"' + escaped + '"';
        }
        return escaped;
    }
}

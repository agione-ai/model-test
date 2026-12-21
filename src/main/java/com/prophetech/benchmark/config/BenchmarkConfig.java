package com.prophetech.benchmark.config;

import org.springframework.stereotype.Component;

import java.nio.file.Path;
import java.time.Duration;

@Component
public class BenchmarkConfig {

    public record Defaults(
            EndpointConfig endpointA,
            EndpointConfig endpointB,
            String prompt,
            int maxTokens,
            int concurrency,
            Duration connectTimeout,
            Duration readTimeout,
            Duration writeTimeout,
            Path outputCsvPath
    ) {
    }

    public record EndpointConfig(
            String name,
            String baseUrl,
            String apiKey,
            String model,
            String protocol,
            String authMode,
            String requestPath,
            String requestHeaders,
            String requestBody
    ) {
    }

    public static final class FileConfig {
        public Endpoint endpointA;
        public Endpoint endpointB;
        public String prompt;
        public Integer maxTokens;
        public Integer concurrency;
        public Long connectTimeoutSeconds;
        public Long readTimeoutSeconds;
        public Long writeTimeoutSeconds;
        public String outputCsvPath;

        public Defaults toDefaults() {
            validate();
            return new Defaults(
                    new EndpointConfig(endpointA.name, endpointA.baseUrl, endpointA.apiKey, endpointA.model, endpointA.protocol, endpointA.authMode, endpointA.requestPath, endpointA.requestHeaders, endpointA.requestBody),
                    new EndpointConfig(endpointB.name, endpointB.baseUrl, endpointB.apiKey, endpointB.model, endpointB.protocol, endpointB.authMode, endpointB.requestPath, endpointB.requestHeaders, endpointB.requestBody),
                    prompt,
                    maxTokens == null ? 256 : maxTokens,
                    concurrency == null ? 5 : concurrency,
                    Duration.ofSeconds(connectTimeoutSeconds == null ? 30 : connectTimeoutSeconds),
                    Duration.ofSeconds(readTimeoutSeconds == null ? 120 : readTimeoutSeconds),
                    Duration.ofSeconds(writeTimeoutSeconds == null ? 30 : writeTimeoutSeconds),
                    Path.of(outputCsvPath == null || outputCsvPath.isBlank() ? "benchmark-report.csv" : outputCsvPath)
            );
        }

        private void validate() {
            if (endpointA == null || endpointB == null) {
                throw new IllegalArgumentException("endpointA and endpointB are required in config file");
            }
            if (isBlank(prompt)) {
                throw new IllegalArgumentException("prompt is required in config file");
            }
            endpointA.validate("endpointA");
            endpointB.validate("endpointB");
        }
    }

    public static final class Endpoint {
        public String name;
        public String baseUrl;
        public String apiKey;
        public String model;
        public String protocol;
        public String authMode;
        public String requestPath;
        public String requestHeaders;
        public String requestBody;

        private void validate(String prefix) {
            if (isBlank(name)) {
                throw new IllegalArgumentException(prefix + ".name is required in config file");
            }
            if (isBlank(baseUrl)) {
                throw new IllegalArgumentException(prefix + ".baseUrl is required in config file");
            }
            if (isBlank(apiKey)) {
                throw new IllegalArgumentException(prefix + ".apiKey is required in config file");
            }
            if (isBlank(model)) {
                throw new IllegalArgumentException(prefix + ".model is required in config file");
            }
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}

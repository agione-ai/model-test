package com.prophetech.benchmark.mocker.monitoring.persistence;

public class ModelMockerMetricRollupEntity {
    private Long id;
    private long minuteEpoch;
    private String platform;
    private String mockerCode;
    private String model;
    private String protocol;
    private String accessKeyFingerprint;
    private int stream;
    private long requestCount;
    private long successCount;
    private long errorCount;
    private long authFailureCount;
    private long interruptedCount;
    private long inputTokens;
    private long cacheTokens;
    private long outputTokens;
    private long totalTokens;
    private long firstTokenLatencySumMs;
    private long firstTokenLatencyCount;
    private long firstTokenLatencyMaxMs;
    private long completionLatencySumMs;
    private long completionLatencyCount;
    private long completionLatencyMaxMs;
    private String createdAt;
    private String updatedAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public long getMinuteEpoch() { return minuteEpoch; }
    public void setMinuteEpoch(long minuteEpoch) { this.minuteEpoch = minuteEpoch; }
    public String getPlatform() { return platform; }
    public void setPlatform(String platform) { this.platform = platform; }
    public String getMockerCode() { return mockerCode; }
    public void setMockerCode(String mockerCode) { this.mockerCode = mockerCode; }
    public String getModel() { return model; }
    public void setModel(String model) { this.model = model; }
    public String getProtocol() { return protocol; }
    public void setProtocol(String protocol) { this.protocol = protocol; }
    public String getAccessKeyFingerprint() { return accessKeyFingerprint; }
    public void setAccessKeyFingerprint(String accessKeyFingerprint) { this.accessKeyFingerprint = accessKeyFingerprint; }
    public int getStream() { return stream; }
    public void setStream(int stream) { this.stream = stream; }
    public long getRequestCount() { return requestCount; }
    public void setRequestCount(long requestCount) { this.requestCount = requestCount; }
    public long getSuccessCount() { return successCount; }
    public void setSuccessCount(long successCount) { this.successCount = successCount; }
    public long getErrorCount() { return errorCount; }
    public void setErrorCount(long errorCount) { this.errorCount = errorCount; }
    public long getAuthFailureCount() { return authFailureCount; }
    public void setAuthFailureCount(long authFailureCount) { this.authFailureCount = authFailureCount; }
    public long getInterruptedCount() { return interruptedCount; }
    public void setInterruptedCount(long interruptedCount) { this.interruptedCount = interruptedCount; }
    public long getInputTokens() { return inputTokens; }
    public void setInputTokens(long inputTokens) { this.inputTokens = inputTokens; }
    public long getCacheTokens() { return cacheTokens; }
    public void setCacheTokens(long cacheTokens) { this.cacheTokens = cacheTokens; }
    public long getOutputTokens() { return outputTokens; }
    public void setOutputTokens(long outputTokens) { this.outputTokens = outputTokens; }
    public long getTotalTokens() { return totalTokens; }
    public void setTotalTokens(long totalTokens) { this.totalTokens = totalTokens; }
    public long getFirstTokenLatencySumMs() { return firstTokenLatencySumMs; }
    public void setFirstTokenLatencySumMs(long firstTokenLatencySumMs) { this.firstTokenLatencySumMs = firstTokenLatencySumMs; }
    public long getFirstTokenLatencyCount() { return firstTokenLatencyCount; }
    public void setFirstTokenLatencyCount(long firstTokenLatencyCount) { this.firstTokenLatencyCount = firstTokenLatencyCount; }
    public long getFirstTokenLatencyMaxMs() { return firstTokenLatencyMaxMs; }
    public void setFirstTokenLatencyMaxMs(long firstTokenLatencyMaxMs) { this.firstTokenLatencyMaxMs = firstTokenLatencyMaxMs; }
    public long getCompletionLatencySumMs() { return completionLatencySumMs; }
    public void setCompletionLatencySumMs(long completionLatencySumMs) { this.completionLatencySumMs = completionLatencySumMs; }
    public long getCompletionLatencyCount() { return completionLatencyCount; }
    public void setCompletionLatencyCount(long completionLatencyCount) { this.completionLatencyCount = completionLatencyCount; }
    public long getCompletionLatencyMaxMs() { return completionLatencyMaxMs; }
    public void setCompletionLatencyMaxMs(long completionLatencyMaxMs) { this.completionLatencyMaxMs = completionLatencyMaxMs; }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) { this.createdAt = createdAt; }
    public String getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(String updatedAt) { this.updatedAt = updatedAt; }
}

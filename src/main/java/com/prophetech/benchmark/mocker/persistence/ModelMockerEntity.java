package com.prophetech.benchmark.mocker.persistence;

public class ModelMockerEntity {
    private Long id;
    private String mockerCode;
    private String name;
    private String protocol;
    private String model;
    private String accessKeyMode;
    private String accessKeyCiphertext;
    private String accessKeyMaskedJson;
    private String firstTokenLatencyJson;
    private String completionLatencyJson;
    private String outputTokensJson;
    private String streamPacingMode;
    private Long minChunkIntervalMs;
    private Long maxChunkIntervalMs;
    private String samplePath;
    private boolean enabled;
    private String createdAt;
    private String updatedAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getMockerCode() { return mockerCode; }
    public void setMockerCode(String mockerCode) { this.mockerCode = mockerCode; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getProtocol() { return protocol; }
    public void setProtocol(String protocol) { this.protocol = protocol; }
    public String getModel() { return model; }
    public void setModel(String model) { this.model = model; }
    public String getAccessKeyMode() { return accessKeyMode; }
    public void setAccessKeyMode(String accessKeyMode) { this.accessKeyMode = accessKeyMode; }
    public String getAccessKeyCiphertext() { return accessKeyCiphertext; }
    public void setAccessKeyCiphertext(String accessKeyCiphertext) { this.accessKeyCiphertext = accessKeyCiphertext; }
    public String getAccessKeyMaskedJson() { return accessKeyMaskedJson; }
    public void setAccessKeyMaskedJson(String accessKeyMaskedJson) { this.accessKeyMaskedJson = accessKeyMaskedJson; }
    public String getFirstTokenLatencyJson() { return firstTokenLatencyJson; }
    public void setFirstTokenLatencyJson(String firstTokenLatencyJson) { this.firstTokenLatencyJson = firstTokenLatencyJson; }
    public String getCompletionLatencyJson() { return completionLatencyJson; }
    public void setCompletionLatencyJson(String completionLatencyJson) { this.completionLatencyJson = completionLatencyJson; }
    public String getOutputTokensJson() { return outputTokensJson; }
    public void setOutputTokensJson(String outputTokensJson) { this.outputTokensJson = outputTokensJson; }
    public String getStreamPacingMode() { return streamPacingMode; }
    public void setStreamPacingMode(String streamPacingMode) { this.streamPacingMode = streamPacingMode; }
    public Long getMinChunkIntervalMs() { return minChunkIntervalMs; }
    public void setMinChunkIntervalMs(Long minChunkIntervalMs) { this.minChunkIntervalMs = minChunkIntervalMs; }
    public Long getMaxChunkIntervalMs() { return maxChunkIntervalMs; }
    public void setMaxChunkIntervalMs(Long maxChunkIntervalMs) { this.maxChunkIntervalMs = maxChunkIntervalMs; }
    public String getSamplePath() { return samplePath; }
    public void setSamplePath(String samplePath) { this.samplePath = samplePath; }
    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean enabled) { this.enabled = enabled; }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) { this.createdAt = createdAt; }
    public String getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(String updatedAt) { this.updatedAt = updatedAt; }
}

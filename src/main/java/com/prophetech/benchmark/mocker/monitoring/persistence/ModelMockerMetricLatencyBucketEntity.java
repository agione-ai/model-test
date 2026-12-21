package com.prophetech.benchmark.mocker.monitoring.persistence;

public class ModelMockerMetricLatencyBucketEntity {
    private Long id;
    private long minuteEpoch;
    private String platform;
    private String mockerCode;
    private String model;
    private String protocol;
    private String accessKeyFingerprint;
    private int stream;
    private String latencyType;
    private long bucketUpperBoundMs;
    private long bucketCount;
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
    public String getLatencyType() { return latencyType; }
    public void setLatencyType(String latencyType) { this.latencyType = latencyType; }
    public long getBucketUpperBoundMs() { return bucketUpperBoundMs; }
    public void setBucketUpperBoundMs(long bucketUpperBoundMs) { this.bucketUpperBoundMs = bucketUpperBoundMs; }
    public long getBucketCount() { return bucketCount; }
    public void setBucketCount(long bucketCount) { this.bucketCount = bucketCount; }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String createdAt) { this.createdAt = createdAt; }
    public String getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(String updatedAt) { this.updatedAt = updatedAt; }
}

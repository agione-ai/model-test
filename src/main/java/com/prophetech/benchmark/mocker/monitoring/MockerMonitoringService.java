package com.prophetech.benchmark.mocker.monitoring;

import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerLiveEventDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricDimensionDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMetricTimeseriesPointDto;
import com.prophetech.benchmark.mocker.monitoring.dto.MockerMonitoringOverviewDto;
import com.prophetech.benchmark.mocker.monitoring.model.MockerLiveEvent;
import com.prophetech.benchmark.mocker.monitoring.model.MockerLatencyHistogram;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMetricAccumulator;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMetricAggregate;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMetricKey;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMetricSnapshot;
import com.prophetech.benchmark.mocker.monitoring.model.MockerMonitoringContext;
import com.prophetech.benchmark.mocker.monitoring.persistence.ModelMockerMetricLatencyBucketEntity;
import com.prophetech.benchmark.mocker.monitoring.persistence.ModelMockerMetricRollupEntity;
import com.prophetech.benchmark.mocker.monitoring.persistence.ModelMockerMetricRollupMapper;
import com.prophetech.benchmark.mocker.runtime.MockCompletionPlan;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedDeque;
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Function;
import java.util.stream.Stream;

@Service
public class MockerMonitoringService {
    private static final int MAX_RANGE_MINUTES = 7 * 24 * 60;
    private static final int MAX_LIVE_EVENTS = 80;
    private static final long FLUSH_GRACE_SECONDS = 300;
    private static final String LATENCY_TYPE_FIRST_TOKEN = "FIRST_TOKEN";
    private static final String LATENCY_TYPE_COMPLETION = "COMPLETION";

    private final MockerRequestIdentityResolver identityResolver;
    private final ModelMockerMetricRollupMapper rollupMapper;
    private final Map<MockerMetricKey, MockerMetricAccumulator> realtimeBuckets = new ConcurrentHashMap<>();
    private final ConcurrentLinkedDeque<MockerLiveEvent> liveEvents = new ConcurrentLinkedDeque<>();
    private final LongAdder activeRequests = new LongAdder();
    private final LongAdder activeStreams = new LongAdder();
    private final LongAdder activeVirtualTasks = new LongAdder();

    public MockerMonitoringService(MockerRequestIdentityResolver identityResolver, ModelMockerMetricRollupMapper rollupMapper) {
        this.identityResolver = identityResolver;
        this.rollupMapper = rollupMapper;
    }

    public MockerMonitoringContext begin(ModelMockerConfig config, HttpServletRequest request, boolean stream) {
        Instant now = Instant.now();
        MockerMetricKey key = new MockerMetricKey(
                minuteEpoch(now),
                identityResolver.platform(request),
                config.code(),
                config.model(),
                config.protocol().name(),
                identityResolver.accessKeyFingerprint(request),
                stream
        );
        realtimeBuckets.computeIfAbsent(key, ignored -> new MockerMetricAccumulator()).recordRequest();
        activeRequests.increment();
        if (stream) {
            activeStreams.increment();
        }
        return MockerMonitoringContext.create(key);
    }

    public void recordAuthFailure(MockerMonitoringContext context) {
        realtimeBuckets.computeIfAbsent(context.key(), ignored -> new MockerMetricAccumulator()).recordAuthFailure();
        addLiveEvent(context, "warning", "Access key rejected.");
        finishActive(context);
    }

    public void recordCompletion(MockerMonitoringContext context, MockCompletionPlan plan, boolean success, boolean interrupted) {
        Long firstTokenLatency = plan.firstTokenError() ? null : plan.firstTokenDelayMs();
        recordCompletion(context, plan.usage(), success, interrupted, firstTokenLatency, plan.completionDelayMs());
    }

    public void recordCompletion(
            MockerMonitoringContext context,
            com.prophetech.benchmark.mocker.runtime.TokenUsage usage,
            boolean success,
            boolean interrupted,
            Long firstTokenLatencyMs,
            Long completionLatencyMs
    ) {
        realtimeBuckets.computeIfAbsent(context.key(), ignored -> new MockerMetricAccumulator())
                .recordCompletion(usage, success, interrupted, firstTokenLatencyMs, completionLatencyMs);
        if (!success || interrupted) {
            addLiveEvent(context, interrupted ? "error" : "warning", "Mocker request finished with an error.");
        }
        finishActive(context);
    }

    public void virtualTaskStarted() {
        activeVirtualTasks.increment();
    }

    public void virtualTaskFinished() {
        activeVirtualTasks.add(-1);
    }

    public MockerMonitoringOverviewDto overview(int rangeMinutes, String platform, String model, String accessKeyFingerprint) {
        int normalizedRange = normalizeRange(rangeMinutes);
        long nowMinute = minuteEpoch(Instant.now());
        long fromMinute = nowMinute - ((long) normalizedRange - 1) * 60L;
        Map<MockerMetricKey, LatencyBucketArrays> persistedLatencyBuckets = findLatencyBuckets(fromMinute, nowMinute);
        List<MockerMetricSnapshot> snapshots = Stream.concat(
                        rollupMapper.findRange(fromMinute, nowMinute).stream()
                                .map(entity -> toSnapshot(entity, persistedLatencyBuckets.get(keyOf(entity)))),
                        realtimeBuckets.entrySet().stream()
                                .filter(entry -> entry.getKey().minuteEpoch() >= fromMinute)
                                .map(entry -> entry.getValue().snapshot(entry.getKey()))
                )
                .filter(snapshot -> matches(snapshot.key(), platform, model, accessKeyFingerprint))
                .filter(snapshot -> !snapshot.empty())
                .toList();

        MockerMetricAggregate totals = new MockerMetricAggregate();
        MockerMetricAggregate currentMinuteTotals = new MockerMetricAggregate();
        Map<Long, MockerMetricAggregate> timeseries = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> models = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> currentMinuteModels = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> accessKeys = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> currentMinuteAccessKeys = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> platforms = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> currentMinutePlatforms = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> protocols = new ConcurrentHashMap<>();
        Map<String, MockerMetricAggregate> currentMinuteProtocols = new ConcurrentHashMap<>();
        Map<String, Map<Long, MockerMetricAggregate>> modelMinuteSeries = new ConcurrentHashMap<>();
        Map<String, Map<Long, MockerMetricAggregate>> accessKeyMinuteSeries = new ConcurrentHashMap<>();
        Map<String, Map<Long, MockerMetricAggregate>> platformMinuteSeries = new ConcurrentHashMap<>();
        Map<String, Map<Long, MockerMetricAggregate>> protocolMinuteSeries = new ConcurrentHashMap<>();
        for (MockerMetricSnapshot snapshot : snapshots) {
            totals.add(snapshot);
            timeseries.computeIfAbsent(snapshot.key().minuteEpoch(), ignored -> new MockerMetricAggregate()).add(snapshot);
            models.computeIfAbsent(snapshot.key().model(), ignored -> new MockerMetricAggregate()).add(snapshot);
            accessKeys.computeIfAbsent(snapshot.key().accessKeyFingerprint(), ignored -> new MockerMetricAggregate()).add(snapshot);
            platforms.computeIfAbsent(snapshot.key().platform(), ignored -> new MockerMetricAggregate()).add(snapshot);
            protocols.computeIfAbsent(snapshot.key().protocol(), ignored -> new MockerMetricAggregate()).add(snapshot);
            addByMinute(modelMinuteSeries, snapshot.key().model(), snapshot);
            addByMinute(accessKeyMinuteSeries, snapshot.key().accessKeyFingerprint(), snapshot);
            addByMinute(platformMinuteSeries, snapshot.key().platform(), snapshot);
            addByMinute(protocolMinuteSeries, snapshot.key().protocol(), snapshot);
            if (snapshot.key().minuteEpoch() == nowMinute) {
                currentMinuteTotals.add(snapshot);
                currentMinuteModels.computeIfAbsent(snapshot.key().model(), ignored -> new MockerMetricAggregate()).add(snapshot);
                currentMinuteAccessKeys.computeIfAbsent(snapshot.key().accessKeyFingerprint(), ignored -> new MockerMetricAggregate()).add(snapshot);
                currentMinutePlatforms.computeIfAbsent(snapshot.key().platform(), ignored -> new MockerMetricAggregate()).add(snapshot);
                currentMinuteProtocols.computeIfAbsent(snapshot.key().protocol(), ignored -> new MockerMetricAggregate()).add(snapshot);
            }
        }
        RatePeak totalsPeak = ratePeak(timeseries);

        return new MockerMonitoringOverviewDto(
                Instant.now().toString(),
                normalizedRange,
                totals.toTotals(
                        currentMinuteTotals,
                        normalizedRange,
                        totalsPeak.rpm(),
                        totalsPeak.tpm(),
                        activeRequests.sum(),
                        activeStreams.sum(),
                        activeVirtualTasks.sum()
                ),
                toTimeseries(fromMinute, nowMinute, timeseries),
                toDimensions(models, currentMinuteModels, modelMinuteSeries, Function.identity(), 10, normalizedRange),
                toDimensions(accessKeys, currentMinuteAccessKeys, accessKeyMinuteSeries, Function.identity(), 10, normalizedRange),
                toDimensions(platforms, currentMinutePlatforms, platformMinuteSeries, Function.identity(), 10, normalizedRange),
                toDimensions(protocols, currentMinuteProtocols, protocolMinuteSeries, Function.identity(), 10, normalizedRange),
                toLiveEvents(platform, model, accessKeyFingerprint)
        );
    }

    @Transactional
    public void flushClosedBuckets() {
        long flushBefore = minuteEpoch(Instant.now()) - FLUSH_GRACE_SECONDS;
        List<Map.Entry<MockerMetricKey, MockerMetricAccumulator>> entries = realtimeBuckets.entrySet().stream()
                .filter(entry -> entry.getKey().minuteEpoch() < flushBefore)
                .toList();
        for (Map.Entry<MockerMetricKey, MockerMetricAccumulator> entry : entries) {
            MockerMetricSnapshot snapshot = entry.getValue().snapshot(entry.getKey());
            if (!snapshot.empty()) {
                rollupMapper.upsert(toEntity(snapshot));
                for (ModelMockerMetricLatencyBucketEntity bucketEntity : toLatencyBucketEntities(snapshot)) {
                    rollupMapper.upsertLatencyBucket(bucketEntity);
                }
            }
            realtimeBuckets.remove(entry.getKey(), entry.getValue());
        }
    }

    @Transactional
    public void cleanupExpiredRollups() {
        long beforeMinute = minuteEpoch(Instant.now().minusSeconds(MAX_RANGE_MINUTES * 60L));
        rollupMapper.deleteBefore(beforeMinute);
        rollupMapper.deleteLatencyBucketsBefore(beforeMinute);
    }

    private void finishActive(MockerMonitoringContext context) {
        activeRequests.add(-1);
        if (context.key().stream()) {
            activeStreams.add(-1);
        }
    }

    private void addLiveEvent(MockerMonitoringContext context, String severity, String message) {
        MockerMetricKey key = context.key();
        liveEvents.addFirst(new MockerLiveEvent(
                Instant.now(),
                severity,
                key.platform(),
                key.mockerCode(),
                key.model(),
                key.accessKeyFingerprint(),
                message
        ));
        while (liveEvents.size() > MAX_LIVE_EVENTS) {
            liveEvents.pollLast();
        }
    }

    private List<MockerMetricTimeseriesPointDto> toTimeseries(long fromMinute, long nowMinute, Map<Long, MockerMetricAggregate> aggregates) {
        List<MockerMetricTimeseriesPointDto> points = new ArrayList<>();
        for (long minute = fromMinute; minute <= nowMinute; minute += 60) {
            points.add(aggregates.getOrDefault(minute, new MockerMetricAggregate()).toPoint(minute));
        }
        return points;
    }

    private List<MockerMetricDimensionDto> toDimensions(
            Map<String, MockerMetricAggregate> aggregates,
            Map<String, MockerMetricAggregate> currentMinuteAggregates,
            Map<String, Map<Long, MockerMetricAggregate>> minuteAggregates,
            Function<String, String> labeler,
            int limit,
            int rangeMinutes
    ) {
        return aggregates.entrySet().stream()
                .sorted(Comparator.comparingLong(entry -> -entry.getValue().totalTokens()))
                .limit(limit)
                .map(entry -> {
                    RatePeak peak = ratePeak(minuteAggregates.get(entry.getKey()));
                    return entry.getValue().toDimension(
                            entry.getKey(),
                            labeler.apply(entry.getKey()),
                            currentMinuteAggregates.get(entry.getKey()),
                            rangeMinutes,
                            peak.rpm(),
                            peak.tpm()
                    );
                })
                .toList();
    }

    private void addByMinute(Map<String, Map<Long, MockerMetricAggregate>> aggregates, String key, MockerMetricSnapshot snapshot) {
        aggregates.computeIfAbsent(key, ignored -> new ConcurrentHashMap<>())
                .computeIfAbsent(snapshot.key().minuteEpoch(), ignored -> new MockerMetricAggregate())
                .add(snapshot);
    }

    private RatePeak ratePeak(Map<Long, MockerMetricAggregate> aggregates) {
        if (aggregates == null || aggregates.isEmpty()) {
            return new RatePeak(0, 0);
        }
        double peakRpm = 0;
        double peakTpm = 0;
        for (MockerMetricAggregate aggregate : aggregates.values()) {
            peakRpm = Math.max(peakRpm, aggregate.requestCount());
            peakTpm = Math.max(peakTpm, aggregate.totalTokens());
        }
        return new RatePeak(peakRpm, peakTpm);
    }

    private List<MockerLiveEventDto> toLiveEvents(String platform, String model, String accessKeyFingerprint) {
        return liveEvents.stream()
                .filter(event -> blank(platform) || event.platform().equals(platform))
                .filter(event -> blank(model) || event.model().equals(model))
                .filter(event -> blank(accessKeyFingerprint) || event.accessKeyFingerprint().equals(accessKeyFingerprint))
                .limit(20)
                .map(event -> new MockerLiveEventDto(
                        event.occurredAt().toString(),
                        event.severity(),
                        event.platform(),
                        event.mockerCode(),
                        event.model(),
                        event.accessKeyFingerprint(),
                        event.message()
                ))
                .toList();
    }

    private boolean matches(MockerMetricKey key, String platform, String model, String accessKeyFingerprint) {
        return (blank(platform) || key.platform().equals(platform))
                && (blank(model) || key.model().equals(model))
                && (blank(accessKeyFingerprint) || key.accessKeyFingerprint().equals(accessKeyFingerprint));
    }

    private boolean blank(String value) {
        return value == null || value.isBlank() || "ALL".equalsIgnoreCase(value);
    }

    private int normalizeRange(int rangeMinutes) {
        if (rangeMinutes <= 0) {
            return 30;
        }
        return Math.min(MAX_RANGE_MINUTES, rangeMinutes);
    }

    private long minuteEpoch(Instant instant) {
        return (instant.getEpochSecond() / 60L) * 60L;
    }

    private ModelMockerMetricRollupEntity toEntity(MockerMetricSnapshot snapshot) {
        MockerMetricKey key = snapshot.key();
        String now = Instant.now().toString();
        ModelMockerMetricRollupEntity entity = new ModelMockerMetricRollupEntity();
        entity.setMinuteEpoch(key.minuteEpoch());
        entity.setPlatform(key.platform());
        entity.setMockerCode(key.mockerCode());
        entity.setModel(key.model());
        entity.setProtocol(key.protocol());
        entity.setAccessKeyFingerprint(key.accessKeyFingerprint());
        entity.setStream(key.stream() ? 1 : 0);
        entity.setRequestCount(snapshot.requestCount());
        entity.setSuccessCount(snapshot.successCount());
        entity.setErrorCount(snapshot.errorCount());
        entity.setAuthFailureCount(snapshot.authFailureCount());
        entity.setInterruptedCount(snapshot.interruptedCount());
        entity.setInputTokens(snapshot.inputTokens());
        entity.setCacheTokens(snapshot.cacheTokens());
        entity.setOutputTokens(snapshot.outputTokens());
        entity.setTotalTokens(snapshot.totalTokens());
        entity.setFirstTokenLatencySumMs(snapshot.firstTokenLatencySumMs());
        entity.setFirstTokenLatencyCount(snapshot.firstTokenLatencyCount());
        entity.setFirstTokenLatencyMaxMs(snapshot.firstTokenLatencyMaxMs());
        entity.setCompletionLatencySumMs(snapshot.completionLatencySumMs());
        entity.setCompletionLatencyCount(snapshot.completionLatencyCount());
        entity.setCompletionLatencyMaxMs(snapshot.completionLatencyMaxMs());
        entity.setCreatedAt(now);
        entity.setUpdatedAt(now);
        return entity;
    }

    private MockerMetricKey keyOf(ModelMockerMetricRollupEntity entity) {
        return new MockerMetricKey(
                entity.getMinuteEpoch(),
                entity.getPlatform(),
                entity.getMockerCode(),
                entity.getModel(),
                entity.getProtocol(),
                entity.getAccessKeyFingerprint(),
                entity.getStream() == 1
        );
    }

    private MockerMetricKey keyOf(ModelMockerMetricLatencyBucketEntity entity) {
        return new MockerMetricKey(
                entity.getMinuteEpoch(),
                entity.getPlatform(),
                entity.getMockerCode(),
                entity.getModel(),
                entity.getProtocol(),
                entity.getAccessKeyFingerprint(),
                entity.getStream() == 1
        );
    }

    private MockerMetricSnapshot toSnapshot(ModelMockerMetricRollupEntity entity, LatencyBucketArrays latencyBuckets) {
        return new MockerMetricSnapshot(
                keyOf(entity),
                entity.getRequestCount(),
                entity.getSuccessCount(),
                entity.getErrorCount(),
                entity.getAuthFailureCount(),
                entity.getInterruptedCount(),
                entity.getInputTokens(),
                entity.getCacheTokens(),
                entity.getOutputTokens(),
                entity.getTotalTokens(),
                entity.getFirstTokenLatencySumMs(),
                entity.getFirstTokenLatencyCount(),
                entity.getFirstTokenLatencyMaxMs(),
                entity.getCompletionLatencySumMs(),
                entity.getCompletionLatencyCount(),
                entity.getCompletionLatencyMaxMs(),
                latencyBuckets == null ? MockerLatencyHistogram.emptyBuckets() : latencyBuckets.firstToken(),
                latencyBuckets == null ? MockerLatencyHistogram.emptyBuckets() : latencyBuckets.completion()
        );
    }

    private List<ModelMockerMetricLatencyBucketEntity> toLatencyBucketEntities(MockerMetricSnapshot snapshot) {
        List<ModelMockerMetricLatencyBucketEntity> entities = new ArrayList<>();
        addLatencyBucketEntities(entities, snapshot, LATENCY_TYPE_FIRST_TOKEN, snapshot.firstTokenLatencyBuckets());
        addLatencyBucketEntities(entities, snapshot, LATENCY_TYPE_COMPLETION, snapshot.completionLatencyBuckets());
        return entities;
    }

    private void addLatencyBucketEntities(
            List<ModelMockerMetricLatencyBucketEntity> entities,
            MockerMetricSnapshot snapshot,
            String latencyType,
            long[] buckets
    ) {
        String now = Instant.now().toString();
        MockerMetricKey key = snapshot.key();
        long[] normalized = MockerLatencyHistogram.normalize(buckets);
        for (int index = 0; index < normalized.length; index++) {
            if (normalized[index] <= 0) {
                continue;
            }
            ModelMockerMetricLatencyBucketEntity entity = new ModelMockerMetricLatencyBucketEntity();
            entity.setMinuteEpoch(key.minuteEpoch());
            entity.setPlatform(key.platform());
            entity.setMockerCode(key.mockerCode());
            entity.setModel(key.model());
            entity.setProtocol(key.protocol());
            entity.setAccessKeyFingerprint(key.accessKeyFingerprint());
            entity.setStream(key.stream() ? 1 : 0);
            entity.setLatencyType(latencyType);
            entity.setBucketUpperBoundMs(MockerLatencyHistogram.upperBoundAt(index));
            entity.setBucketCount(normalized[index]);
            entity.setCreatedAt(now);
            entity.setUpdatedAt(now);
            entities.add(entity);
        }
    }

    private Map<MockerMetricKey, LatencyBucketArrays> findLatencyBuckets(long fromMinute, long nowMinute) {
        Map<MockerMetricKey, LatencyBucketArrays> result = new ConcurrentHashMap<>();
        for (ModelMockerMetricLatencyBucketEntity entity : rollupMapper.findLatencyBucketsRange(fromMinute, nowMinute)) {
            result.computeIfAbsent(keyOf(entity), ignored -> new LatencyBucketArrays())
                    .add(entity.getLatencyType(), entity.getBucketUpperBoundMs(), entity.getBucketCount());
        }
        return result;
    }

    private record RatePeak(double rpm, double tpm) {
    }

    private static class LatencyBucketArrays {
        private final long[] firstToken = MockerLatencyHistogram.emptyBuckets();
        private final long[] completion = MockerLatencyHistogram.emptyBuckets();

        void add(String latencyType, long upperBoundMs, long count) {
            if (count <= 0) {
                return;
            }
            long[] target = LATENCY_TYPE_FIRST_TOKEN.equals(latencyType) ? firstToken : completion;
            target[MockerLatencyHistogram.bucketIndexByUpperBound(upperBoundMs)] += count;
        }

        long[] firstToken() {
            return MockerLatencyHistogram.normalize(firstToken);
        }

        long[] completion() {
            return MockerLatencyHistogram.normalize(completion);
        }
    }
}

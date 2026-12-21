package com.prophetech.benchmark.mocker.monitoring.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface ModelMockerMetricRollupMapper {
    void upsert(ModelMockerMetricRollupEntity entity);

    void upsertLatencyBucket(ModelMockerMetricLatencyBucketEntity entity);

    List<ModelMockerMetricRollupEntity> findRange(
            @Param("fromMinuteEpoch") long fromMinuteEpoch,
            @Param("toMinuteEpoch") long toMinuteEpoch
    );

    List<ModelMockerMetricLatencyBucketEntity> findLatencyBucketsRange(
            @Param("fromMinuteEpoch") long fromMinuteEpoch,
            @Param("toMinuteEpoch") long toMinuteEpoch
    );

    void deleteBefore(@Param("beforeMinuteEpoch") long beforeMinuteEpoch);

    void deleteLatencyBucketsBefore(@Param("beforeMinuteEpoch") long beforeMinuteEpoch);
}

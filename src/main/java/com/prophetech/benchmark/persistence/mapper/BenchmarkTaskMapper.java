package com.prophetech.benchmark.persistence.mapper;

import com.prophetech.benchmark.persistence.entity.BenchmarkTaskEntity;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface BenchmarkTaskMapper {

    void insert(BenchmarkTaskEntity entity);

    BenchmarkTaskEntity findByTaskId(@Param("taskId") String taskId);

    List<BenchmarkTaskEntity> findRecent(@Param("limit") int limit);

    void updateRunning(@Param("taskId") String taskId, @Param("status") String status, @Param("startedAt") String startedAt);

    void updateProgress(
            @Param("taskId") String taskId,
            @Param("resultJson") String resultJson,
            @Param("errorMessage") String errorMessage
    );

    void updateSuccess(
            @Param("taskId") String taskId,
            @Param("status") String status,
            @Param("finishedAt") String finishedAt,
            @Param("resultJson") String resultJson,
            @Param("csvPath") String csvPath
    );

    void updateFailure(
            @Param("taskId") String taskId,
            @Param("status") String status,
            @Param("finishedAt") String finishedAt,
            @Param("errorMessage") String errorMessage
    );
}

package com.prophetech.benchmark.mocker.model;

/**
 * 流式 SSE 输出节奏控制模式。
 * TOKEN_RATE：按输出 token 与目标分片间隔动态计算分片数。
 * EVEN_DURATION：将剩余总耗时均匀摊分到固定区间的分片数上。
 * FIXED_CHUNKS：按固定分片数输出（复用 min/maxChunkIntervalMs 作为分片数范围），
 * 即使首包与完成延迟均为 0ms 也能按目标分片数突发输出，用于网关静态流式开销测试。
 */
public enum StreamPacingMode {
    TOKEN_RATE,
    EVEN_DURATION,
    FIXED_CHUNKS;

    public static StreamPacingMode of(String value) {
        if (value == null || value.isBlank()) {
            return TOKEN_RATE;
        }
        return StreamPacingMode.valueOf(value.trim().toUpperCase());
    }
}

package com.prophetech.benchmark.mocker.fixture;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.function.LongSupplier;

/** 小容量、短寿命的进程内夹具状态；读写和首次缓存判定在同一锁内完成。 */
final class FeatureFixtureState {
    private record Entry(String value, long deadline) {}
    private final LinkedHashMap<String, Entry> responses = new LinkedHashMap<>();
    private final LinkedHashMap<String, Entry> prefixes = new LinkedHashMap<>();
    private final LongSupplier now;
    private final long ttl;
    private final int capacity;

    FeatureFixtureState() { this(System::nanoTime, Duration.ofMinutes(5).toNanos(), 256); }

    FeatureFixtureState(LongSupplier now, long ttl, int capacity) {
        this.now = now;
        this.ttl = ttl;
        this.capacity = capacity;
    }

    synchronized void remember(String key, String value) { put(responses, key, value, now.getAsLong()); }

    synchronized String read(String key) {
        Entry entry = responses.get(key);
        if (entry != null && now.getAsLong() - entry.deadline() >= 0) {
            responses.remove(key);
            entry = null;
        }
        return entry == null ? null : entry.value();
    }

    synchronized boolean cacheHit(String key) {
        long time = now.getAsLong();
        Entry entry = prefixes.get(key);
        if (entry != null && time - entry.deadline() < 0) return true;
        put(prefixes, key, "", time);
        return false;
    }

    private void put(LinkedHashMap<String, Entry> entries, String key, String value, long time) {
        entries.entrySet().removeIf(e -> time - e.getValue().deadline() >= 0);
        entries.remove(key);
        if (entries.size() >= capacity) entries.pollFirstEntry();
        entries.put(key, new Entry(value, time + ttl));
    }
}

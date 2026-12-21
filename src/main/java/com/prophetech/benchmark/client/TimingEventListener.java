package com.prophetech.benchmark.client;

import okhttp3.*;

import java.net.InetSocketAddress;
import java.net.Proxy;
import java.time.Duration;
import java.time.Instant;

public final class TimingEventListener extends EventListener {

    private Instant connectStart;
    private Instant connectEnd;
    private boolean connectionReused;

    @Override
    public void connectionAcquired(Call call, Connection connection) {
        connectionReused = connectStart == null;
    }

    @Override
    public void connectStart(Call call, InetSocketAddress inetSocketAddress, Proxy proxy) {
        connectStart = Instant.now();
    }

    @Override
    public void secureConnectEnd(Call call, Handshake handshake) {
        connectEnd = Instant.now();
    }

    @Override
    public void connectEnd(Call call, InetSocketAddress inetSocketAddress, Proxy proxy, Protocol protocol) {
        if (connectEnd == null) {
            connectEnd = Instant.now();
        }
    }

    public Long connectionTimeMs() {
        if (connectStart == null || connectEnd == null || connectionReused) {
            return null;
        }
        return Duration.between(connectStart, connectEnd).toMillis();
    }

    public boolean connectionReused() {
        return connectionReused && connectStart == null;
    }

    public static final class Factory implements EventListener.Factory {

        private final ThreadLocal<TimingEventListener> current = new ThreadLocal<>();

        @Override
        public EventListener create(Call call) {
            TimingEventListener listener = new TimingEventListener();
            current.set(listener);
            return listener;
        }

        public TimingEventListener current() {
            return current.get();
        }
    }
}

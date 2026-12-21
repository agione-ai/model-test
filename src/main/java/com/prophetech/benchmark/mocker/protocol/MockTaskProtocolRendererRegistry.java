package com.prophetech.benchmark.mocker.protocol;

import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.springframework.stereotype.Component;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

@Component
public class MockTaskProtocolRendererRegistry {
    private final Map<MockerProtocol, MockTaskProtocolRenderer> renderers = new EnumMap<>(MockerProtocol.class);

    public MockTaskProtocolRendererRegistry(List<MockTaskProtocolRenderer> rendererList) {
        for (MockTaskProtocolRenderer renderer : rendererList) {
            renderers.put(renderer.protocol(), renderer);
        }
    }

    public MockTaskProtocolRenderer get(MockerProtocol protocol) {
        MockTaskProtocolRenderer renderer = renderers.get(protocol);
        if (renderer == null) {
            throw new IllegalArgumentException("Unsupported mocker task protocol.");
        }
        return renderer;
    }

    public boolean supports(MockerProtocol protocol) {
        return renderers.containsKey(protocol);
    }
}

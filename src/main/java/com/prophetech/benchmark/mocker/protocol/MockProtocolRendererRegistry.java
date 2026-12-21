package com.prophetech.benchmark.mocker.protocol;

import com.prophetech.benchmark.mocker.model.MockerProtocol;
import org.springframework.stereotype.Component;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

@Component
public class MockProtocolRendererRegistry {
    private final Map<MockerProtocol, MockProtocolRenderer> renderers = new EnumMap<>(MockerProtocol.class);

    public MockProtocolRendererRegistry(List<MockProtocolRenderer> rendererList) {
        for (MockProtocolRenderer renderer : rendererList) {
            renderers.put(renderer.protocol(), renderer);
        }
    }

    public MockProtocolRenderer get(MockerProtocol protocol) {
        MockProtocolRenderer renderer = renderers.get(protocol);
        if (renderer == null) {
            throw new IllegalArgumentException("Unsupported mocker protocol.");
        }
        return renderer;
    }
}

package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.DistributionBucket;
import com.prophetech.benchmark.mocker.model.DistributionOutcome;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.monitoring.MockerMonitoringService;
import com.prophetech.benchmark.mocker.monitoring.MockerRequestIdentityResolver;
import com.prophetech.benchmark.mocker.monitoring.persistence.ModelMockerMetricRollupMapper;
import com.prophetech.benchmark.mocker.protocol.MockProtocolRendererRegistry;
import com.prophetech.benchmark.mocker.protocol.MockTaskProtocolRendererRegistry;
import com.prophetech.benchmark.mocker.protocol.OpenAiChatRenderer;
import com.prophetech.benchmark.mocker.service.ModelMockerService;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.Executors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ModelMockerRuntimeServiceTimingTest {

    @Test
    void zeroDelayNonStreamReturnsFullServerTimingHeaders() throws Exception {
        ModelMockerConfig config = staticConfig("92001", 32);
        ModelMockerRuntimeService service = buildService(config);

        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/mocker/92001/v1/chat/completions");
        ResponseEntity<StreamingResponseBody> response = service.handle(
                "92001",
                "{\"model\":\"static-chat-0ms\",\"stream\":false,\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}]}",
                request
        );

        assertEquals(HttpStatus.OK, response.getStatusCode());
        String serverTiming = response.getHeaders().getFirst(ModelMockerRuntimeService.HEADER_SERVER_TIMING);
        assertNotNull(serverTiming);
        assertTrue(serverTiming.contains("mocker_plan;dur="));
        assertTrue(serverTiming.contains("mocker_render;dur="));
        assertTrue(serverTiming.contains("mocker_total;dur="));
        assertEquals("92001", response.getHeaders().getFirst(ModelMockerRuntimeService.HEADER_MOCKER_CODE));
        assertEquals("0", response.getHeaders().getFirst(ModelMockerRuntimeService.HEADER_MOCKER_PLANNED_TOTAL_MS));

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        response.getBody().writeTo(out);
        String body = out.toString(StandardCharsets.UTF_8);
        assertTrue(body.contains("\"chat.completion\""));
        assertTrue(body.contains("\"static-chat-0ms\""));
    }

    @Test
    void zeroDelayFixedChunksStreamEmitsMultipleFramesAndTimingHeaders() throws Exception {
        ModelMockerConfig config = staticConfig("92011", 16);
        ModelMockerRuntimeService service = buildService(config);

        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/mocker/92011/v1/chat/completions");
        ResponseEntity<StreamingResponseBody> response = service.handle(
                "92011",
                "{\"model\":\"static-chat-0ms\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"ping\"}]}",
                request
        );

        assertEquals(HttpStatus.OK, response.getStatusCode());
        String serverTiming = response.getHeaders().getFirst(ModelMockerRuntimeService.HEADER_SERVER_TIMING);
        assertNotNull(serverTiming);
        assertTrue(serverTiming.contains("mocker_plan;dur="));
        assertEquals("16", response.getHeaders().getFirst(ModelMockerRuntimeService.HEADER_MOCKER_CHUNK_COUNT));

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        response.getBody().writeTo(out);
        String sse = out.toString(StandardCharsets.UTF_8);
        long dataLines = sse.lines().filter(line -> line.startsWith("data:")).count();
        assertTrue(dataLines >= 16, "Expected at least 16 SSE data frames, got " + dataLines);
        assertTrue(sse.contains("data: [DONE]"));
    }

    private ModelMockerRuntimeService buildService(ModelMockerConfig config) {
        ModelMockerService mockerService = mock(ModelMockerService.class);
        when(mockerService.requireEnabledConfig(config.code())).thenReturn(config);
        ModelMockerMetricRollupMapper rollupMapper = mock(ModelMockerMetricRollupMapper.class);
        MockerRequestIdentityResolver identityResolver = new MockerRequestIdentityResolver();
        MockerMonitoringService monitoringService = new MockerMonitoringService(identityResolver, rollupMapper);
        MockCompletionPlanner planner = new MockCompletionPlanner(
                new DistributionSampler(),
                new MockerSampleRepository(),
                new SampleTextGenerator(),
                new TokenEstimator()
        );
        return new ModelMockerRuntimeService(
                mockerService,
                planner,
                new MockProtocolRendererRegistry(List.of(new OpenAiChatRenderer())),
                new MockTaskProtocolRendererRegistry(List.of()),
                new MockerAccessKeyValidator(identityResolver),
                new SseStreamWriter(new SseFrameFormatter()),
                new MockerMediaTaskStore(Executors.newVirtualThreadPerTaskExecutor(), monitoringService),
                monitoringService,
                Executors.newVirtualThreadPerTaskExecutor()
        );
    }

    private ModelMockerConfig staticConfig(String code, long chunks) {
        return new ModelMockerConfig(
                code,
                "Static Chat 0ms",
                MockerProtocol.OPENAI_CHAT_COMPLETIONS,
                "static-chat-0ms",
                AccessKeyMode.ANY,
                List.of(),
                List.of(new DistributionBucket(100, 0, 0, DistributionOutcome.SUCCESS)),
                List.of(new DistributionBucket(100, 0, 0, DistributionOutcome.SUCCESS)),
                List.of(new DistributionBucket(100, 256, 256, DistributionOutcome.SUCCESS)),
                StreamPacingMode.FIXED_CHUNKS,
                chunks,
                chunks,
                "mocker-samples/openai-chat-rich.json",
                true
        );
    }
}

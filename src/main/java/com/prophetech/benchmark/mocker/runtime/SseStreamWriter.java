package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.protocol.MockProtocolRenderer;
import com.prophetech.benchmark.mocker.protocol.SseFrame;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.io.OutputStream;
import java.util.List;

@Component
public class SseStreamWriter {
    private final SseFrameFormatter frameFormatter;

    public SseStreamWriter(SseFrameFormatter frameFormatter) {
        this.frameFormatter = frameFormatter;
    }

    public MockerStreamResult write(OutputStream outputStream, MockCompletionPlan plan, MockProtocolRenderer renderer) {
        try {
            sleep(plan.firstTokenDelayMs());
            if (plan.firstTokenError()) {
                throw new IOException("Model mocker interrupted before the first token.");
            }
            List<SseFrame> frames = renderer.stream(plan);
            long remainingDelay = Math.max(0, plan.completionDelayMs() - plan.firstTokenDelayMs());
            List<SseFrame> contentFrames = frames.stream().filter(SseFrame::contentFrame).toList();
            // 内容 chunk 数已由 planner 根据目标耗时和节奏配置计算，这里只负责把剩余耗时均匀落到真实 SSE 输出之间。
            long perContentDelay = contentFrames.isEmpty() ? 0 : remainingDelay / contentFrames.size();
            int emittedContentFrames = 0;
            int failureAfterContentFrames = plan.completionError() ? Math.max(1, contentFrames.size() / 2) : Integer.MAX_VALUE;

            for (SseFrame frame : frames) {
                send(outputStream, frame);
                if (frame.contentFrame()) {
                    emittedContentFrames += 1;
                    if (plan.completionError() && emittedContentFrames >= failureAfterContentFrames) {
                        throw new IOException("Model mocker interrupted during streaming.");
                    }
                    sleep(perContentDelay);
                }
            }
            return new MockerStreamResult(true, false);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new MockerStreamResult(false, true);
        } catch (IOException e) {
            return new MockerStreamResult(false, true);
        } catch (Exception e) {
            return new MockerStreamResult(false, true);
        }
    }

    private void send(OutputStream outputStream, SseFrame frame) throws IOException {
        outputStream.write(frameFormatter.format(frame));
        outputStream.flush();
    }

    private void sleep(long millis) throws InterruptedException {
        if (millis <= 0) {
            return;
        }
        Thread.sleep(millis);
    }
}

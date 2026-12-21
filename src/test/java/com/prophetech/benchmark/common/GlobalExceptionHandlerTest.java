package com.prophetech.benchmark.common;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class GlobalExceptionHandlerTest {

    @Test
    void ioExceptionOnSseResponseDoesNotWriteJsonBody() {
        GlobalExceptionHandler handler = new GlobalExceptionHandler();
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/mocker/0001/v1/chat/completions");
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setContentType(MediaType.TEXT_EVENT_STREAM_VALUE);

        ResponseEntity<ResponseMessage<Void>> entity = handler.handleIo(new IOException("broken pipe"), request, response);

        assertEquals(HttpStatus.NO_CONTENT, entity.getStatusCode());
        assertNull(entity.getBody());
    }

    @Test
    void ioExceptionOnMockerRuntimeDoesNotRequireCommittedSseContentType() {
        GlobalExceptionHandler handler = new GlobalExceptionHandler();
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/mocker/0001/v1/chat/completions");
        MockHttpServletResponse response = new MockHttpServletResponse();

        ResponseEntity<ResponseMessage<Void>> entity = handler.handleIo(new IOException("broken pipe"), request, response);

        assertEquals(HttpStatus.NO_CONTENT, entity.getStatusCode());
        assertNull(entity.getBody());
    }

    @Test
    void ioExceptionOnJsonResponseStillUsesResponseMessage() {
        GlobalExceptionHandler handler = new GlobalExceptionHandler();
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/mockers");
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);

        ResponseEntity<ResponseMessage<Void>> entity = handler.handleIo(new IOException("disk failure"), request, response);

        assertEquals(HttpStatus.INTERNAL_SERVER_ERROR, entity.getStatusCode());
        assertEquals(500, entity.getBody().code());
    }
}

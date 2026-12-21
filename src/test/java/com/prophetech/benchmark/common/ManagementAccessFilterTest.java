package com.prophetech.benchmark.common;

import jakarta.servlet.FilterChain;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ManagementAccessFilterTest {

    @Test
    void allowsLoopbackManagementAccessWithoutToken() throws Exception {
        ManagementAccessFilter filter = new ManagementAccessFilter("");
        MockHttpServletRequest request = request("127.0.0.1");
        MockHttpServletResponse response = new MockHttpServletResponse();
        FilterChain chain = new MockFilterChain();

        filter.doFilter(request, response, chain);

        assertEquals(200, response.getStatus());
    }

    @Test
    void rejectsRemoteManagementAccessWhenTokenIsNotConfigured() throws Exception {
        ManagementAccessFilter filter = new ManagementAccessFilter("");
        MockHttpServletRequest request = request("10.0.0.8");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, new MockFilterChain());

        assertEquals(403, response.getStatus());
    }

    @Test
    void doesNotTrustForwardedLoopbackFromUntrustedRemoteClient() throws Exception {
        ManagementAccessFilter filter = new ManagementAccessFilter("");
        MockHttpServletRequest request = request("10.0.0.8");
        request.addHeader("X-Forwarded-For", "127.0.0.1");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, new MockFilterChain());

        assertEquals(403, response.getStatus());
    }

    @Test
    void acceptsConfiguredTokenForRemoteManagementAccess() throws Exception {
        ManagementAccessFilter filter = new ManagementAccessFilter("test-admin-token");
        MockHttpServletRequest request = request("10.0.0.8");
        request.addHeader("X-Model-Tester-Admin-Token", "test-admin-token");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, new MockFilterChain());

        assertEquals(200, response.getStatus());
    }

    @Test
    void rejectsInvalidConfiguredToken() throws Exception {
        ManagementAccessFilter filter = new ManagementAccessFilter("test-admin-token");
        MockHttpServletRequest request = request("10.0.0.8");
        request.addHeader("X-Model-Tester-Admin-Token", "wrong-token");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, new MockFilterChain());

        assertEquals(401, response.getStatus());
    }

    private MockHttpServletRequest request(String remoteAddress) {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setRequestURI("/api/models");
        request.setRemoteAddr(remoteAddress);
        return request;
    }
}

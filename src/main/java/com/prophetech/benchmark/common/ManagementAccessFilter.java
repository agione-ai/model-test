package com.prophetech.benchmark.common;

import com.alibaba.fastjson2.JSON;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.net.InetAddress;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

/**
 * 管理接口默认只允许本机访问；跨机访问必须显式配置管理令牌。
 * 令牌由反向代理或受控客户端通过 X-Model-Tester-Admin-Token 传入，不写入前端构建产物。
 */
@Component
public class ManagementAccessFilter extends OncePerRequestFilter {
    private static final String TOKEN_HEADER = "X-Model-Tester-Admin-Token";
    private final String adminToken;

    public ManagementAccessFilter(@Value("${benchmark.admin-token:}") String adminToken) {
        this.adminToken = adminToken == null ? "" : adminToken.trim();
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        if (!isManagementRequest(request) || isLoopbackClient(request) && adminToken.isBlank()) {
            filterChain.doFilter(request, response);
            return;
        }

        String providedToken = request.getHeader(TOKEN_HEADER);
        if (!adminToken.isBlank() && constantTimeEquals(adminToken, providedToken)) {
            filterChain.doFilter(request, response);
            return;
        }

        int status = adminToken.isBlank() ? HttpServletResponse.SC_FORBIDDEN : HttpServletResponse.SC_UNAUTHORIZED;
        String message = adminToken.isBlank()
                ? "Remote management access is disabled. Configure MODEL_TESTER_ADMIN_TOKEN."
                : "Management API authentication required.";
        response.setStatus(status);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write(JSON.toJSONString(ResponseMessage.failure(status, message)));
    }

    private boolean isManagementRequest(HttpServletRequest request) {
        String uri = request.getRequestURI();
        return uri != null && (uri.equals("/api") || uri.startsWith("/api/"));
    }

    private boolean isLoopbackClient(HttpServletRequest request) {
        if (!isLoopbackAddress(request.getRemoteAddr())) {
            return false;
        }
        String forwardedFor = request.getHeader("X-Forwarded-For");
        if (forwardedFor == null || forwardedFor.isBlank()) {
            return true;
        }
        return isLoopbackAddress(forwardedFor.split(",", 2)[0].trim());
    }

    private boolean isLoopbackAddress(String address) {
        if (address == null || address.isBlank()) {
            return false;
        }
        try {
            return InetAddress.getByName(address).isLoopbackAddress();
        } catch (Exception ignored) {
            return false;
        }
    }

    private boolean constantTimeEquals(String expected, String provided) {
        if (provided == null) {
            return false;
        }
        return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                provided.getBytes(StandardCharsets.UTF_8)
        );
    }
}

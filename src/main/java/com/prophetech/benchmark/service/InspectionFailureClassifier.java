package com.prophetech.benchmark.service;

import com.prophetech.benchmark.model.RequestMetrics;
import org.springframework.stereotype.Component;

@Component
public class InspectionFailureClassifier {

    public String classify(RequestMetrics item) {
        String message = ((item.errorCode() == null ? "" : item.errorCode()) + " "
                + (item.errorMessage() == null ? "" : item.errorMessage()) + " "
                + (item.errorBodyPreview() == null ? "" : item.errorBodyPreview())).toLowerCase();
        if (message.contains("401") || message.contains("403") || message.contains("auth") || message.contains("api key") || message.contains("unauthorized")) {
            return "鉴权失败";
        }
        if (message.contains("timeout") || message.contains("timed out")) {
            return "请求超时";
        }
        if (message.contains("404") || message.contains("not found")) {
            return "路径错误";
        }
        if (message.contains("400") || message.contains("422") || message.contains("invalid")) {
            return "请求参数错误";
        }
        if (message.contains("500") || message.contains("502") || message.contains("503") || message.contains("504")) {
            return "服务端错误";
        }
        if (message.contains("parse") || message.contains("json")) {
            return "返回解析错误";
        }
        return "其他错误";
    }
}

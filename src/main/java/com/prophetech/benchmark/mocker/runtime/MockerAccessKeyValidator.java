package com.prophetech.benchmark.mocker.runtime;

import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.monitoring.MockerRequestIdentityResolver;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;

@Component
public class MockerAccessKeyValidator {
    private final MockerRequestIdentityResolver identityResolver;

    public MockerAccessKeyValidator(MockerRequestIdentityResolver identityResolver) {
        this.identityResolver = identityResolver;
    }

    public boolean validate(ModelMockerConfig config, HttpServletRequest request) {
        if (config.accessKeyMode() == AccessKeyMode.ANY) {
            return true;
        }
        String provided = identityResolver.extractAccessKey(request);
        if (provided == null || provided.isBlank()) {
            return false;
        }
        return config.accessKeys().contains(provided);
    }
}

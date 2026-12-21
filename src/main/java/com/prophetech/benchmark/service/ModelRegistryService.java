package com.prophetech.benchmark.service;

import com.prophetech.benchmark.model.dto.ModelRegistryItemDto;
import com.prophetech.benchmark.model.dto.ModelRegistryUpsertRequestDto;
import com.prophetech.benchmark.persistence.entity.ModelRegistryEntity;
import com.prophetech.benchmark.persistence.mapper.ModelRegistryMapper;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

@Service
public class ModelRegistryService {
    private final ModelRegistryMapper mapper;
    private final SecretCryptoService cryptoService;

    public ModelRegistryService(ModelRegistryMapper mapper, SecretCryptoService cryptoService) {
        this.mapper = mapper;
        this.cryptoService = cryptoService;
    }

    public List<ModelRegistryItemDto> list() {
        return mapper.findAll().stream().map(this::toDto).toList();
    }

    public ModelRegistryItemDto create(ModelRegistryUpsertRequestDto request) {
        if (request.apiKey() == null || request.apiKey().isBlank()) {
            throw new IllegalArgumentException("新增模型时必须填写 API Key");
        }
        Instant now = Instant.now();
        ModelRegistryEntity entity = new ModelRegistryEntity();
        entity.setModelId(UUID.randomUUID().toString());
        entity.setName(request.name());
        entity.setBaseUrl(request.baseUrl());
        entity.setApiKeyCiphertext(cryptoService.encrypt(request.apiKey()));
        entity.setApiKeyMasked(mask(request.apiKey()));
        entity.setModel(request.model());
        entity.setProtocol(request.protocol());
        entity.setAuthMode(request.authMode());
        entity.setRequestPath(request.requestPath());
        entity.setRequestHeaders(request.requestHeaders());
        entity.setRequestBody(request.requestBody());
        entity.setEnabled(request.enabled());
        entity.setCreatedAt(now.toString());
        entity.setUpdatedAt(now.toString());
        mapper.insert(entity);
        return toDto(entity);
    }

    public ModelRegistryItemDto update(String modelId, ModelRegistryUpsertRequestDto request) {
        ModelRegistryEntity existing = require(modelId);
        existing.setName(request.name());
        existing.setBaseUrl(request.baseUrl());
        if (request.apiKey() != null && !request.apiKey().isBlank()) {
            existing.setApiKeyCiphertext(cryptoService.encrypt(request.apiKey()));
            existing.setApiKeyMasked(mask(request.apiKey()));
        }
        existing.setModel(request.model());
        existing.setProtocol(request.protocol());
        existing.setAuthMode(request.authMode());
        existing.setRequestPath(request.requestPath());
        existing.setRequestHeaders(request.requestHeaders());
        existing.setRequestBody(request.requestBody());
        existing.setEnabled(request.enabled());
        existing.setUpdatedAt(Instant.now().toString());
        mapper.update(existing);
        return toDto(existing);
    }

    public void delete(String modelId) {
        require(modelId);
        mapper.delete(modelId);
    }

    public List<ModelRegistryEntity> findEnabledByIds(List<String> modelIds) {
        return mapper.findByIds(modelIds).stream().filter(ModelRegistryEntity::isEnabled).toList();
    }

    public String decryptApiKey(ModelRegistryEntity entity) {
        return cryptoService.decrypt(entity.getApiKeyCiphertext());
    }

    public ModelRegistryEntity requireEnabled(String modelId) {
        ModelRegistryEntity entity = require(modelId);
        if (!entity.isEnabled()) {
            throw new IllegalArgumentException("模型未启用: " + modelId);
        }
        return entity;
    }

    private ModelRegistryEntity require(String modelId) {
        ModelRegistryEntity entity = mapper.findByModelId(modelId);
        if (entity == null) {
            throw new IllegalArgumentException("模型不存在: " + modelId);
        }
        return entity;
    }

    private ModelRegistryItemDto toDto(ModelRegistryEntity entity) {
        return new ModelRegistryItemDto(
                entity.getModelId(),
                entity.getName(),
                entity.getBaseUrl(),
                entity.getApiKeyMasked(),
                entity.getApiKeyCiphertext() != null && !entity.getApiKeyCiphertext().isBlank(),
                entity.getModel(),
                entity.getProtocol(),
                entity.getAuthMode(),
                entity.getRequestPath(),
                entity.getRequestHeaders(),
                entity.getRequestBody(),
                entity.isEnabled(),
                entity.getCreatedAt(),
                entity.getUpdatedAt()
        );
    }

    private String mask(String apiKey) {
        if (apiKey == null || apiKey.isBlank()) {
            return "";
        }
        int suffixLength = Math.min(4, apiKey.length());
        return "****" + apiKey.substring(apiKey.length() - suffixLength);
    }
}

package com.prophetech.benchmark.mocker.service;

import com.alibaba.fastjson2.JSON;
import com.prophetech.benchmark.mocker.dto.DistributionBucketDto;
import com.prophetech.benchmark.mocker.dto.ModelMockerItemDto;
import com.prophetech.benchmark.mocker.dto.ModelMockerUpsertRequestDto;
import com.prophetech.benchmark.mocker.model.AccessKeyMode;
import com.prophetech.benchmark.mocker.model.DistributionBucket;
import com.prophetech.benchmark.mocker.model.DistributionOutcome;
import com.prophetech.benchmark.mocker.model.MockerProtocol;
import com.prophetech.benchmark.mocker.model.ModelMockerConfig;
import com.prophetech.benchmark.mocker.model.StreamPacingMode;
import com.prophetech.benchmark.mocker.persistence.ModelMockerEntity;
import com.prophetech.benchmark.mocker.persistence.ModelMockerMapper;
import com.prophetech.benchmark.service.SecretCryptoService;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;

@Service
public class ModelMockerService {
    private final ModelMockerMapper mapper;
    private final SecretCryptoService cryptoService;

    public ModelMockerService(ModelMockerMapper mapper, SecretCryptoService cryptoService) {
        this.mapper = mapper;
        this.cryptoService = cryptoService;
    }

    public List<ModelMockerItemDto> list() {
        return mapper.findAll().stream().map(this::toDto).toList();
    }

    public ModelMockerItemDto create(ModelMockerUpsertRequestDto request) {
        String code = normalizeCode(request.code());
        if (code == null || code.isBlank()) {
            code = nextCode();
        }
        if (mapper.findByCode(code) != null) {
            throw new IllegalArgumentException("Model mocker code already exists.");
        }
        ModelMockerEntity entity = new ModelMockerEntity();
        entity.setMockerCode(code);
        applyRequest(entity, request, true);
        Instant now = Instant.now();
        entity.setCreatedAt(now.toString());
        entity.setUpdatedAt(now.toString());
        mapper.insert(entity);
        return toDto(entity);
    }

    public ModelMockerItemDto update(String code, ModelMockerUpsertRequestDto request) {
        ModelMockerEntity entity = require(code);
        applyRequest(entity, request, false);
        entity.setUpdatedAt(Instant.now().toString());
        mapper.update(entity);
        return toDto(entity);
    }

    public void delete(String code) {
        require(code);
        mapper.delete(code);
    }

    public ModelMockerConfig requireEnabledConfig(String code) {
        ModelMockerEntity entity = require(code);
        if (!entity.isEnabled()) {
            throw new IllegalArgumentException("Model mocker is disabled.");
        }
        return toConfig(entity);
    }

    private ModelMockerEntity require(String code) {
        ModelMockerEntity entity = mapper.findByCode(code);
        if (entity == null) {
            throw new IllegalArgumentException("Model mocker not found.");
        }
        return entity;
    }

    private void applyRequest(ModelMockerEntity entity, ModelMockerUpsertRequestDto request, boolean creating) {
        AccessKeyMode accessKeyMode = AccessKeyMode.of(request.accessKeyMode());
        validateDistribution(request.firstTokenLatency(), "first token latency");
        validateDistribution(request.completionLatency(), "completion latency");
        validateDistribution(request.outputTokens(), "output tokens");
        entity.setName(request.name().trim());
        entity.setProtocol(MockerProtocol.of(request.protocol()).name());
        entity.setModel(request.model().trim());
        entity.setAccessKeyMode(accessKeyMode.name());
        applyAccessKeys(entity, request.accessKeys(), accessKeyMode, creating);
        entity.setFirstTokenLatencyJson(JSON.toJSONString(request.firstTokenLatency()));
        entity.setCompletionLatencyJson(JSON.toJSONString(request.completionLatency()));
        entity.setOutputTokensJson(JSON.toJSONString(request.outputTokens()));
        applyStreamPacing(entity, request);
        entity.setSamplePath(request.samplePath().trim());
        entity.setEnabled(request.enabled());
    }

    private void applyStreamPacing(ModelMockerEntity entity, ModelMockerUpsertRequestDto request) {
        StreamPacingMode mode = StreamPacingMode.of(request.streamPacingMode());
        long minInterval = request.minChunkIntervalMs() == null ? MockerDefaults.MIN_CHUNK_INTERVAL_MS : request.minChunkIntervalMs();
        long maxInterval = request.maxChunkIntervalMs() == null ? MockerDefaults.MAX_CHUNK_INTERVAL_MS : request.maxChunkIntervalMs();
        if (minInterval < 0 || maxInterval < 0) {
            throw new IllegalArgumentException("Stream chunk interval must be greater than or equal to zero.");
        }
        if (maxInterval < minInterval) {
            throw new IllegalArgumentException("Stream max chunk interval must be greater than or equal to min interval.");
        }
        entity.setStreamPacingMode(mode.name());
        entity.setMinChunkIntervalMs(minInterval);
        entity.setMaxChunkIntervalMs(maxInterval);
    }

    private void applyAccessKeys(ModelMockerEntity entity, List<String> accessKeys, AccessKeyMode accessKeyMode, boolean creating) {
        List<String> normalized = normalizeKeys(accessKeys);
        if (accessKeyMode == AccessKeyMode.ANY) {
            entity.setAccessKeyCiphertext(null);
            entity.setAccessKeyMaskedJson(JSON.toJSONString(List.of()));
            return;
        }
        if (normalized.isEmpty()) {
            if (creating || entity.getAccessKeyCiphertext() == null || entity.getAccessKeyCiphertext().isBlank()) {
                throw new IllegalArgumentException("Access keys are required when key validation is enabled.");
            }
            return;
        }
        if (accessKeyMode == AccessKeyMode.SINGLE && normalized.size() != 1) {
            throw new IllegalArgumentException("Single access key mode accepts exactly one access key.");
        }
        entity.setAccessKeyCiphertext(cryptoService.encrypt(JSON.toJSONString(normalized)));
        entity.setAccessKeyMaskedJson(JSON.toJSONString(normalized.stream().map(this::mask).toList()));
    }

    private void validateDistribution(List<DistributionBucketDto> buckets, String label) {
        if (buckets == null || buckets.isEmpty()) {
            throw new IllegalArgumentException("Distribution is required for " + label + ".");
        }
        for (DistributionBucketDto bucket : buckets) {
            if (bucket.max() < bucket.min()) {
                throw new IllegalArgumentException("Distribution max must be greater than or equal to min for " + label + ".");
            }
            DistributionOutcome.of(bucket.outcome());
        }
    }

    private List<String> normalizeKeys(List<String> accessKeys) {
        if (accessKeys == null) {
            return List.of();
        }
        return accessKeys.stream()
                .map(value -> value == null ? "" : value.trim())
                .filter(value -> !value.isBlank())
                .distinct()
                .toList();
    }

    private ModelMockerItemDto toDto(ModelMockerEntity entity) {
        return new ModelMockerItemDto(
                entity.getMockerCode(),
                entity.getName(),
                entity.getProtocol(),
                entity.getModel(),
                entity.getAccessKeyMode(),
                parseStringList(entity.getAccessKeyMaskedJson()),
                parseBucketList(entity.getFirstTokenLatencyJson()),
                parseBucketList(entity.getCompletionLatencyJson()),
                parseBucketList(entity.getOutputTokensJson()),
                streamPacingMode(entity).name(),
                minChunkIntervalMs(entity),
                maxChunkIntervalMs(entity),
                entity.getSamplePath(),
                entity.isEnabled(),
                "/mocker/" + entity.getMockerCode(),
                entity.getCreatedAt(),
                entity.getUpdatedAt()
        );
    }

    private ModelMockerConfig toConfig(ModelMockerEntity entity) {
        return new ModelMockerConfig(
                entity.getMockerCode(),
                entity.getName(),
                MockerProtocol.of(entity.getProtocol()),
                entity.getModel(),
                AccessKeyMode.of(entity.getAccessKeyMode()),
                decryptKeys(entity.getAccessKeyCiphertext()),
                parseBucketList(entity.getFirstTokenLatencyJson()).stream().map(this::toBucket).toList(),
                parseBucketList(entity.getCompletionLatencyJson()).stream().map(this::toBucket).toList(),
                parseBucketList(entity.getOutputTokensJson()).stream().map(this::toBucket).toList(),
                streamPacingMode(entity),
                minChunkIntervalMs(entity),
                maxChunkIntervalMs(entity),
                entity.getSamplePath(),
                entity.isEnabled()
        );
    }

    private DistributionBucket toBucket(DistributionBucketDto dto) {
        return new DistributionBucket(dto.weight(), dto.min(), dto.max(), DistributionOutcome.of(dto.outcome()));
    }

    private List<String> decryptKeys(String ciphertext) {
        if (ciphertext == null || ciphertext.isBlank()) {
            return List.of();
        }
        return parseStringList(cryptoService.decrypt(ciphertext));
    }

    private List<String> parseStringList(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        return JSON.parseArray(json, String.class);
    }

    private List<DistributionBucketDto> parseBucketList(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        return JSON.parseArray(json, DistributionBucketDto.class);
    }

    private StreamPacingMode streamPacingMode(ModelMockerEntity entity) {
        return StreamPacingMode.of(entity.getStreamPacingMode());
    }

    private long minChunkIntervalMs(ModelMockerEntity entity) {
        return entity.getMinChunkIntervalMs() == null ? MockerDefaults.MIN_CHUNK_INTERVAL_MS : entity.getMinChunkIntervalMs();
    }

    private long maxChunkIntervalMs(ModelMockerEntity entity) {
        return entity.getMaxChunkIntervalMs() == null ? MockerDefaults.MAX_CHUNK_INTERVAL_MS : entity.getMaxChunkIntervalMs();
    }

    private String nextCode() {
        return mapper.findAll().stream()
                .map(ModelMockerEntity::getMockerCode)
                .map(this::parseCode)
                .max(Comparator.naturalOrder())
                .map(value -> String.format("%04d", value + 1))
                .orElse("0001");
    }

    private Integer parseCode(String code) {
        try {
            return Integer.parseInt(code);
        } catch (Exception ignored) {
            return 0;
        }
    }

    private String normalizeCode(String code) {
        if (code == null || code.isBlank()) {
            return null;
        }
        String trimmed = code.trim();
        if (!trimmed.matches("\\d{1,8}")) {
            throw new IllegalArgumentException("Model mocker code must contain digits only.");
        }
        return trimmed.length() >= 4 ? trimmed : String.format("%04d", Integer.parseInt(trimmed));
    }

    private String mask(String accessKey) {
        if (accessKey == null || accessKey.isBlank()) {
            return "";
        }
        String suffix = accessKey.substring(Math.max(0, accessKey.length() - 4));
        return "****" + suffix;
    }
}

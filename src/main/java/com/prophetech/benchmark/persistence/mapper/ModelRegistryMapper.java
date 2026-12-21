package com.prophetech.benchmark.persistence.mapper;

import com.prophetech.benchmark.persistence.entity.ModelRegistryEntity;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface ModelRegistryMapper {
    void insert(ModelRegistryEntity entity);
    void update(ModelRegistryEntity entity);
    void delete(@Param("modelId") String modelId);
    ModelRegistryEntity findByModelId(@Param("modelId") String modelId);
    List<ModelRegistryEntity> findAll();
    List<ModelRegistryEntity> findByIds(@Param("modelIds") List<String> modelIds);
}

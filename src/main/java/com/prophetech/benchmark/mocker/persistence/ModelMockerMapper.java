package com.prophetech.benchmark.mocker.persistence;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

import java.util.List;

@Mapper
public interface ModelMockerMapper {
    void insert(ModelMockerEntity entity);
    void update(ModelMockerEntity entity);
    void delete(@Param("mockerCode") String mockerCode);
    ModelMockerEntity findByCode(@Param("mockerCode") String mockerCode);
    List<ModelMockerEntity> findAll();
}

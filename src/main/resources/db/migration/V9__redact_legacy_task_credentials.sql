-- 历史版本曾把比较任务解析后的 API Key 写入 request_json。
-- 新代码在写入前已经脱敏；这里清理已有运行库中的旧记录。
UPDATE benchmark_task
SET request_json = json_set(
        request_json,
        '$.endpointA.apiKey', '****',
        '$.endpointB.apiKey', '****'
    )
WHERE json_valid(request_json) = 1
  AND json_type(request_json, '$.endpointA.apiKey') IS NOT NULL
  AND json_type(request_json, '$.endpointB.apiKey') IS NOT NULL;

-- 旧版错误响应可能把上游凭据回显在 result_json 中。
-- 无法安全地在 SQLite SQL 中递归重建任意 JSON，因此只清除命中高置信度凭据前缀的历史结果。
UPDATE benchmark_task
SET result_json = NULL
WHERE lower(result_json) LIKE '%sk-%'
   OR lower(result_json) LIKE '%ak-%';

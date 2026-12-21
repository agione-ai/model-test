insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0004',
       'Volc Seedream 5.0 Image Mocker',
       'VOLC_IMAGE_GENERATIONS',
       'doubao-seedream-5-0-260128',
       'ANY',
       null,
       '[]',
       '[{"weight":70,"min":500,"max":1500,"outcome":"SUCCESS"},{"weight":25,"min":1501,"max":5000,"outcome":"SUCCESS"},{"weight":5,"min":500,"max":2000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":2500,"max":8000,"outcome":"SUCCESS"},{"weight":25,"min":8001,"max":30000,"outcome":"SUCCESS"},{"weight":5,"min":2500,"max":15000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":8000,"max":20000,"outcome":"SUCCESS"},{"weight":30,"min":20001,"max":60000,"outcome":"SUCCESS"}]',
       'TOKEN_RATE',
       120,
       320,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0004');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0005',
       'Volc Seedream 4.5 Image Mocker',
       'VOLC_IMAGE_GENERATIONS',
       'doubao-seedream-4-5-251128',
       'ANY',
       null,
       '[]',
       '[{"weight":70,"min":500,"max":1500,"outcome":"SUCCESS"},{"weight":25,"min":1501,"max":5000,"outcome":"SUCCESS"},{"weight":5,"min":500,"max":2000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":2500,"max":8000,"outcome":"SUCCESS"},{"weight":25,"min":8001,"max":30000,"outcome":"SUCCESS"},{"weight":5,"min":2500,"max":15000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":8000,"max":20000,"outcome":"SUCCESS"},{"weight":30,"min":20001,"max":60000,"outcome":"SUCCESS"}]',
       'TOKEN_RATE',
       120,
       320,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0005');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0006',
       'Ali Wan 2.7 Image Mocker',
       'ALI_IMAGE_GENERATIONS',
       'wan2.7-image',
       'ANY',
       null,
       '[]',
       '[{"weight":70,"min":500,"max":1500,"outcome":"SUCCESS"},{"weight":25,"min":1501,"max":5000,"outcome":"SUCCESS"},{"weight":5,"min":500,"max":2000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":2500,"max":8000,"outcome":"SUCCESS"},{"weight":25,"min":8001,"max":30000,"outcome":"SUCCESS"},{"weight":5,"min":2500,"max":15000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":8000,"max":20000,"outcome":"SUCCESS"},{"weight":30,"min":20001,"max":60000,"outcome":"SUCCESS"}]',
       'TOKEN_RATE',
       120,
       320,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0006');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0007',
       'Ali Wan 2.7 Image Pro Mocker',
       'ALI_IMAGE_GENERATIONS',
       'wan2.7-image-pro',
       'ANY',
       null,
       '[]',
       '[{"weight":70,"min":500,"max":1500,"outcome":"SUCCESS"},{"weight":25,"min":1501,"max":5000,"outcome":"SUCCESS"},{"weight":5,"min":500,"max":2000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":2500,"max":8000,"outcome":"SUCCESS"},{"weight":25,"min":8001,"max":30000,"outcome":"SUCCESS"},{"weight":5,"min":2500,"max":15000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":8000,"max":20000,"outcome":"SUCCESS"},{"weight":30,"min":20001,"max":60000,"outcome":"SUCCESS"}]',
       'TOKEN_RATE',
       120,
       320,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0007');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0008',
       'Volc Seedance 2.0 Fast Video Mocker',
       'VOLC_VIDEO_TASKS',
       'doubao-seedance-2-0-fast-260128',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0008');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0009',
       'Volc Seedance 2.0 Video Mocker',
       'VOLC_VIDEO_TASKS',
       'doubao-seedance-2-0-260128',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0009');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0010',
       'Ali Wan 2.7 Image-to-Video Mocker',
       'ALI_VIDEO_TASKS',
       'wan2.7-i2v',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0010');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0011',
       'Ali Wan 2.7 Reference-to-Video Mocker',
       'ALI_VIDEO_TASKS',
       'wan2.7-r2v',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0011');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0012',
       'Ali Wan 2.7 Text-to-Video Mocker',
       'ALI_VIDEO_TASKS',
       'wan2.7-t2v',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0012');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0013',
       'Ali Wan 2.7 Video Edit Mocker',
       'ALI_VIDEO_TASKS',
       'wan2.7-videoedit',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":3000,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":3500,"max":9000,"outcome":"SUCCESS"},{"weight":20,"min":9001,"max":20000,"outcome":"SUCCESS"},{"weight":5,"min":3500,"max":12000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1500,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":15000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       250,
       750,
       'mocker-samples/media-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0013');

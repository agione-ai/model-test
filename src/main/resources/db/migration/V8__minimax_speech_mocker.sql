insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, stream_pacing_mode, min_chunk_interval_ms, max_chunk_interval_ms, sample_path, enabled, created_at, updated_at)
select '0014',
       'MiniMax Speech T2A Mocker',
       'MINIMAX_SPEECH_T2A',
       'speech-2.8-hd',
       'ANY',
       null,
       '[]',
       '[{"weight":75,"min":300,"max":1200,"outcome":"SUCCESS"},{"weight":20,"min":1201,"max":2500,"outcome":"SUCCESS"},{"weight":5,"min":300,"max":1500,"outcome":"ERROR"}]',
       '[{"weight":75,"min":1200,"max":4500,"outcome":"SUCCESS"},{"weight":20,"min":4501,"max":12000,"outcome":"SUCCESS"},{"weight":5,"min":1200,"max":6000,"outcome":"ERROR"}]',
       '[{"weight":70,"min":1200,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":5001,"max":16000,"outcome":"SUCCESS"}]',
       'EVEN_DURATION',
       80,
       240,
       'mocker-samples/speech-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0014');

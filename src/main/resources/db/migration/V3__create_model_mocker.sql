create table if not exists model_mocker (
    id integer primary key autoincrement,
    mocker_code text not null unique,
    name text not null,
    protocol text not null,
    model text not null,
    access_key_mode text not null default 'ANY',
    access_key_ciphertext text,
    access_key_masked_json text not null default '[]',
    first_token_latency_json text not null,
    completion_latency_json text not null,
    output_tokens_json text not null,
    sample_path text not null,
    enabled integer not null default 1,
    created_at text not null,
    updated_at text not null
);

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, sample_path, enabled, created_at, updated_at)
select '0001',
       'OpenAI Chat Local Mocker',
       'OPENAI_CHAT_COMPLETIONS',
       'mocker-openai-chat',
       'ANY',
       null,
       '[]',
       '[{"weight":60,"min":1000,"max":3000,"outcome":"SUCCESS"},{"weight":30,"min":4000,"max":30000,"outcome":"SUCCESS"},{"weight":9,"min":31000,"max":60000,"outcome":"SUCCESS"},{"weight":1,"min":1000,"max":3000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":3000,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":6000,"max":60000,"outcome":"SUCCESS"},{"weight":9,"min":61000,"max":120000,"outcome":"SUCCESS"},{"weight":1,"min":3000,"max":120000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":10000,"max":30000,"outcome":"SUCCESS"},{"weight":30,"min":30001,"max":100000,"outcome":"SUCCESS"},{"weight":10,"min":100001,"max":1000000,"outcome":"SUCCESS"}]',
       'mocker-samples/openai-chat-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0001');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, sample_path, enabled, created_at, updated_at)
select '0002',
       'OpenAI Responses Local Mocker',
       'OPENAI_RESPONSES',
       'mocker-openai-responses',
       'ANY',
       null,
       '[]',
       '[{"weight":60,"min":1000,"max":3000,"outcome":"SUCCESS"},{"weight":30,"min":4000,"max":30000,"outcome":"SUCCESS"},{"weight":9,"min":31000,"max":60000,"outcome":"SUCCESS"},{"weight":1,"min":1000,"max":3000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":3000,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":6000,"max":60000,"outcome":"SUCCESS"},{"weight":9,"min":61000,"max":120000,"outcome":"SUCCESS"},{"weight":1,"min":3000,"max":120000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":10000,"max":30000,"outcome":"SUCCESS"},{"weight":30,"min":30001,"max":100000,"outcome":"SUCCESS"},{"weight":10,"min":100001,"max":1000000,"outcome":"SUCCESS"}]',
       'mocker-samples/openai-responses-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0002');

insert into model_mocker(mocker_code, name, protocol, model, access_key_mode, access_key_ciphertext, access_key_masked_json, first_token_latency_json, completion_latency_json, output_tokens_json, sample_path, enabled, created_at, updated_at)
select '0003',
       'Anthropic Messages Local Mocker',
       'ANTHROPIC_MESSAGES',
       'mocker-anthropic-messages',
       'ANY',
       null,
       '[]',
       '[{"weight":60,"min":1000,"max":3000,"outcome":"SUCCESS"},{"weight":30,"min":4000,"max":30000,"outcome":"SUCCESS"},{"weight":9,"min":31000,"max":60000,"outcome":"SUCCESS"},{"weight":1,"min":1000,"max":3000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":3000,"max":5000,"outcome":"SUCCESS"},{"weight":30,"min":6000,"max":60000,"outcome":"SUCCESS"},{"weight":9,"min":61000,"max":120000,"outcome":"SUCCESS"},{"weight":1,"min":3000,"max":120000,"outcome":"ERROR"}]',
       '[{"weight":60,"min":10000,"max":30000,"outcome":"SUCCESS"},{"weight":30,"min":30001,"max":100000,"outcome":"SUCCESS"},{"weight":10,"min":100001,"max":1000000,"outcome":"SUCCESS"}]',
       'mocker-samples/anthropic-messages-rich.json',
       1,
       datetime('now'),
       datetime('now')
where not exists(select 1 from model_mocker where mocker_code = '0003');

alter table benchmark_task add column task_type text not null default 'COMPARE';

create table if not exists model_registry (
    id integer primary key autoincrement,
    model_id text not null unique,
    name text not null,
    base_url text not null,
    api_key_ciphertext text not null,
    api_key_masked text not null,
    model text not null,
    protocol text,
    auth_mode text,
    request_path text,
    request_headers text,
    request_body text,
    enabled integer not null default 1,
    created_at text not null,
    updated_at text not null
);

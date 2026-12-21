create table if not exists model_mocker_metric_rollup (
    id integer primary key autoincrement,
    minute_epoch integer not null,
    platform text not null,
    mocker_code text not null,
    model text not null,
    protocol text not null,
    access_key_fingerprint text not null,
    stream integer not null,
    request_count integer not null default 0,
    success_count integer not null default 0,
    error_count integer not null default 0,
    auth_failure_count integer not null default 0,
    interrupted_count integer not null default 0,
    input_tokens integer not null default 0,
    cache_tokens integer not null default 0,
    output_tokens integer not null default 0,
    total_tokens integer not null default 0,
    first_token_latency_sum_ms integer not null default 0,
    first_token_latency_count integer not null default 0,
    first_token_latency_max_ms integer not null default 0,
    completion_latency_sum_ms integer not null default 0,
    completion_latency_count integer not null default 0,
    completion_latency_max_ms integer not null default 0,
    created_at text not null,
    updated_at text not null,
    unique(minute_epoch, platform, mocker_code, model, protocol, access_key_fingerprint, stream)
);

create index if not exists idx_model_mocker_metric_rollup_minute on model_mocker_metric_rollup(minute_epoch);
create index if not exists idx_model_mocker_metric_rollup_model on model_mocker_metric_rollup(model, minute_epoch);
create index if not exists idx_model_mocker_metric_rollup_ak on model_mocker_metric_rollup(access_key_fingerprint, minute_epoch);

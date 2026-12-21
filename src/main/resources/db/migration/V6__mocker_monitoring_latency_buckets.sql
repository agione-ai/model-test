create table if not exists model_mocker_metric_latency_bucket (
    id integer primary key autoincrement,
    minute_epoch integer not null,
    platform text not null,
    mocker_code text not null,
    model text not null,
    protocol text not null,
    access_key_fingerprint text not null,
    stream integer not null,
    latency_type text not null,
    bucket_upper_bound_ms integer not null,
    bucket_count integer not null default 0,
    created_at text not null,
    updated_at text not null,
    unique(
        minute_epoch,
        platform,
        mocker_code,
        model,
        protocol,
        access_key_fingerprint,
        stream,
        latency_type,
        bucket_upper_bound_ms
    )
);

create index if not exists idx_model_mocker_metric_latency_bucket_minute
    on model_mocker_metric_latency_bucket(minute_epoch);

create index if not exists idx_model_mocker_metric_latency_bucket_model
    on model_mocker_metric_latency_bucket(model, minute_epoch);

create index if not exists idx_model_mocker_metric_latency_bucket_ak
    on model_mocker_metric_latency_bucket(access_key_fingerprint, minute_epoch);

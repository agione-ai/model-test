alter table model_mocker add column stream_pacing_mode text not null default 'TOKEN_RATE';
alter table model_mocker add column min_chunk_interval_ms integer not null default 80;
alter table model_mocker add column max_chunk_interval_ms integer not null default 250;

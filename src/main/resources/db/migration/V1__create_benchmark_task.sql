create table if not exists benchmark_task (
    id integer primary key autoincrement,
    task_id text not null unique,
    status text not null,
    created_at text not null,
    started_at text,
    finished_at text,
    error_message text,
    endpoint_a_name text not null,
    endpoint_b_name text not null,
    prompt_preview text not null,
    request_json text not null,
    result_json text,
    csv_path text
);

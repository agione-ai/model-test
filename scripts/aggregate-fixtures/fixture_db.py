"""给隔离的 model-tester SQLite 写入受控 Mock；Flyway 仍拥有表结构。"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from datetime import datetime, timezone

# 固定隔离名称及数字 code。重跑不产生新的模型，也不修改其他所有者数据。
FIXTURES = (
    ('91001', 'agg-fast', 120, 600, False),
    ('91002', 'agg-slow-first', 650, 1250, False),
    ('91003', 'agg-slow-generation', 120, 2520, False),
    ('91004', 'agg-first-failure', 120, 600, True),
    ('91005', 'agg-late-failure', 120, 600, True),
)
FIELDS = ('name', 'protocol', 'model', 'access_key_mode', 'access_key_ciphertext',
          'access_key_masked_json', 'first_token_latency_json', 'completion_latency_json',
          'output_tokens_json', 'sample_path', 'enabled', 'stream_pacing_mode',
          'min_chunk_interval_ms', 'max_chunk_interval_ms')
JSON_FIELDS = {'access_key_masked_json', 'first_token_latency_json', 'completion_latency_json',
               'output_tokens_json'}


class FixtureConflict(ValueError):
    def __init__(self, code, fields):
        self.code = code
        self.fields = tuple(fields)
        super().__init__(f'CONFLICT {code}: {", ".join(self.fields)}; no rows were changed.')


def changed_fields(found, expected):
    changes = []
    for name, actual, required in zip(FIELDS, found, expected):
        if name in JSON_FIELDS:
            try:
                actual = json.loads(actual)
                required = json.loads(required)
            except (TypeError, ValueError):
                changes.append(name)
                continue
        if actual != required:
            changes.append(name)
    return changes


def bucket(value, error=False):
    return json.dumps([dict(weight=100, min=value, max=value, outcome='ERROR' if error else 'SUCCESS')],
                      separators=(',', ':'))


def fixture_values(code, model, first, total, fail):
    return ('Aggregate QA: ' + model, 'OPENAI_CHAT_COMPLETIONS', model, 'ANY', None, '[]',
            bucket(first, fail and code == '91004'), bucket(total, fail and code == '91005'),
            bucket(96), 'mocker-samples/openai-chat-rich.json', 1, 'TOKEN_RATE', 40, 40)


def ensure_schema(con):
    columns = {row[1] for row in con.execute('PRAGMA table_info(model_mocker)')}
    if not set(FIELDS).union(('mocker_code', 'created_at', 'updated_at')).issubset(columns):
        raise ValueError('Run the application Flyway migrations before loading fixtures.')


def update_fixtures(db, action):
    with closing(sqlite3.connect(db.as_uri() + ('?mode=rw' if action in ('apply', 'rollback') else '?mode=ro'),
                                 uri=True, timeout=5)) as con, con:
        if action in ('apply', 'rollback'):
            # 锁住读后写，确保第二个进程不会覆盖具有相同 code 的数据。
            con.execute('BEGIN IMMEDIATE')
        ensure_schema(con)
        counts = dict(created=0, matched=0, missing=0, removed=0, matched_codes=[], created_codes=[])
        for fixture in FIXTURES:
            code = fixture[0]
            expected = fixture_values(*fixture)
            found = con.execute(f"SELECT {','.join(FIELDS)} FROM model_mocker WHERE mocker_code=?", (code,)).fetchone()
            if found is not None and (changes := changed_fields(found, expected)):
                raise FixtureConflict(code, changes)
            if action == 'rollback' and found is not None:
                con.execute('DELETE FROM model_mocker WHERE mocker_code=?', (code,))
                counts['removed'] += 1
            elif found is not None:
                counts['matched'] += 1
                counts['matched_codes'].append(code)
            elif action == 'apply':
                now = datetime.now(timezone.utc).isoformat()
                values = (code, *expected, now, now)
                con.execute(f"INSERT INTO model_mocker (mocker_code,{','.join(FIELDS)},created_at,updated_at) "
                            f"VALUES ({','.join('?' for _ in values)})", values)
                counts['created'] += 1
                counts['created_codes'].append(code)
            else:
                counts['missing'] += 1
        if action == 'verify' and counts['missing']:
            raise ValueError('Expected Mock fixtures are missing.')
        return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'apply', 'verify', 'rollback'))
    parser.add_argument('--db', required=True, type=Path)
    args = parser.parse_args()
    db = args.db.resolve(strict=True)
    # 仓库自带的历史数据库只能作参考，不能成为运行数据的写入目标。
    if (db.parent / 'pom.xml').is_file() or db.name != 'benchmark.db':
        parser.error('Use the existing runtime data/benchmark.db, not a checked-in sample.')
    try:
        counts = update_fixtures(db, args.action)
        for code in counts['matched_codes']:
            print(f'SKIPPED_EXISTING mocker_code={code}: matching configuration.', file=sys.stderr)
        print(json.dumps(counts))
    except (ValueError, sqlite3.Error) as err:
        parser.exit(1, f'{err}\n')


if __name__ == '__main__':
    main()

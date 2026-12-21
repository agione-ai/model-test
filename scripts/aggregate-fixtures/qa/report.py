"""Persist a result ledger and publish an Excel report for every QA run."""
from datetime import datetime
from functools import partial
import json
import os
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from .workbook import strategy_summaries, write_xlsx

TZ = ZoneInfo('Asia/Shanghai')


class Report:
    def __init__(self, root, *, strategy_run=True):
        self.started = datetime.now(TZ)
        self.run_id = self.started.strftime('%Y%m%d-%H%M%S-') + uuid4().hex[:8]
        self.root = Path(root)
        self.directory = self.root / self.run_id
        self.directory.mkdir(parents=True)
        self.rows = []
        self.namespace = None
        self.strategy_run = strategy_run

    def strategy(self, slug):
        return partial(self.add, strategy=slug)

    def add(self, stage, case, status, detail, **fields):
        self.rows.append(dict(stage=stage, case=case, status=status, detail=detail, **fields))
        if fields.get('kind') != 'call' and not any(k in fields for k in ('http','ttft','elapsed')):
            print(f'[{status}] {stage} / {case}: {detail}', flush=True)

    def finish(self):
        summaries = strategy_summaries(self)
        source = self.directory / 'report.json'
        source.write_text(json.dumps(dict(runId=self.run_id, timestamp=self.started.isoformat(timespec='seconds'),
                                          strategySummary=summaries, rows=self.rows), ensure_ascii=False,
                                    indent=2) + '\n', encoding='utf-8')
        output = self.directory / 'report.xlsx'
        write_xlsx(output, self, summaries)
        if self.root == Path('/reports') and os.geteuid() == 0:
            owner = self.root.stat()
            for path in (source, output, self.directory):
                os.chown(path, owner.st_uid, owner.st_gid)
        self.print_summary(summaries, output, source)
        return 1 if any(r['status']=='FAIL' for r in self.rows) else 2 if any(r['status']=='BLOCKED' for r in self.rows) else 0

    def print_summary(self, summaries, output, source):
        """在终端输出 5 个聚合策略的结论概述及详细报告路径。"""
        host_root = os.environ.get('QA_HOST_REPORTS') if self.root == Path('/reports') else None
        if self.strategy_run:
            print('\n==================== 聚合策略测试结果概述 ====================', flush=True)
            print(f'运行 ID: {self.run_id}', flush=True)
            for item in summaries:
                hits = item['hits']
                hit_text = f"{hits['A']}/{hits['B']}/{hits['C']}"
                print(
                    f"- [{item['status']}] {item['number']}. {item['name']} | "
                    f"主测={item['attempts']} | 命中 A/B/C={hit_text} | "
                    f"未确认={item['unconfirmed']} | {item['note']}",
                    flush=True,
                )
            print('--------------------------------------------------------------', flush=True)
            print(f'报告目录: {self.directory}', flush=True)
            if host_root:
                print(f'宿主机报告目录: {Path(host_root) / self.run_id}', flush=True)
                print(f'宿主机 Excel: {Path(host_root) / self.run_id / "report.xlsx"}', flush=True)
                print(f'宿主机 JSON:  {Path(host_root) / self.run_id / "report.json"}', flush=True)
            print('==============================================================', flush=True)
        elif host_root:
            print(f'Host Report Dir: {Path(host_root) / self.run_id}', flush=True)
        print(f'Excel: {output}\nJSON: {source}', flush=True)

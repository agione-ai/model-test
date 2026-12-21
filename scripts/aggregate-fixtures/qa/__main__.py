"""Local Compose QA entry point."""
import argparse
from contextlib import contextmanager
import fcntl
import os
import signal

from .client import Blocked, Gateway
from .experience import run_experience
from .local import database_owner, failure_contrast, local_database, recover, seed
from .probes import verify_case
from .provision import Provision
from .report import Report
from .runtime import run_strategy_suite


@contextmanager
def run_lock(env, *, exclusive):
    volume = local_database(env).parent
    with (volume/'.qa.lock').open('a') as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
        except BlockingIOError:
            raise Blocked('Another QA run holds this Compose volume lock.') from None
        yield


def execute(args, env, report):
    if env.get('QA_IN_CONTAINER') != '1':
        raise Blocked('Run this command through the qa Compose service.')
    contrast = args.failure_contrast or env.get('AGIONE_ENABLE_FAILURE_CONTRAST') == '1'
    if args.command == 'run' and not args.mock_only and (contrast or args.experience_contrast):
        if args.verify_existing or env.get('AGIONE_ISOLATED_TEST') != '1':
            raise Blocked('Contrast scenarios need write mode and AGIONE_ISOLATED_TEST=1 on isolated fixtures.')
    with run_lock(env, exclusive=not args.verify_existing):
        if args.command == 'recover':
            if args.verify_existing:
                raise Blocked('Recovery requires an exclusive write run.')
            db = local_database(env)
            with database_owner(db):
                changed = recover(db)
            report.add('SQLite','恢复夹具 B','PASS','Interrupted failure injection restored.' if changed else 'No recovery needed.')
            return
        mode = args.command if args.command in ('apply','verify','plan','rollback') else 'verify' if args.verify_existing else 'apply'
        if args.verify_existing and mode in ('apply','rollback'):
            raise Blocked('--verify-existing does not permit a SQLite write.')
        if mode == 'rollback' and not args.confirm_unused_fixtures:
            raise Blocked('Confirm test traffic is stopped and no published models reference these fixtures; use --confirm-unused-fixtures.')
        db = seed(env,report,mode)
        if args.command not in ('run','provision') or args.mock_only:
            return
        api = Gateway(env, require_inference=args.command=='run')
        manager = Provision(api,env,report.add,read_only=args.verify_existing)
        report.namespace = manager.ns
        aggregates, children = manager.run()
        if args.command == 'provision':
            return
        if not args.allow_paid_inference:
            raise Blocked('Review the configured prices and pass --allow-paid-inference to send Gateway requests.')
        fault = None
        if contrast:
            fault = failure_contrast(db, env['QA_APP_URL'].rstrip('/'), env)
        run_strategy_suite(
            api,
            manager,
            aggregates,
            children,
            samples=args.samples,
            fault=fault,
            experience_contrast=args.experience_contrast,
            report=report,
            verify_fn=verify_case,
            experience_fn=run_experience,
        )


def interrupt(_signum,_frame):
    raise KeyboardInterrupt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('run','provision','apply','verify','plan','rollback','recover','ingress'),nargs='?',default='run')
    p.add_argument('--mock-only',action='store_true')
    p.add_argument('--verify-existing',action='store_true')
    p.add_argument('--samples',type=int,default=None,choices=range(6,101),metavar='6..100')
    p.add_argument('--failure-contrast',action='store_true')
    p.add_argument('--experience-contrast',action='store_true')
    p.add_argument('--confirm-unused-fixtures',action='store_true')
    p.add_argument('--allow-paid-inference',action='store_true',help='Confirm the authorized run may consume test quota.')
    args = p.parse_args()
    if args.command == 'ingress':
        from .ingress import serve
        return serve()
    os.umask(0o027)
    signal.signal(signal.SIGTERM,interrupt)
    report = Report(os.environ.get('QA_REPORTS','/reports'), strategy_run=args.command=='run' and not args.mock_only)
    try:
        execute(args,os.environ,report)
    except Blocked as exc:
        report.add('执行','前置或冲突','BLOCKED',str(exc))
    except KeyboardInterrupt:
        report.add('执行','中止','FAIL','Run interrupted; check SQLite recovery evidence before retrying.')
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        report.add('执行','任务失败','FAIL',type(exc).__name__)
    finally:
        code = report.finish()
    return code


if __name__ == '__main__':
    raise SystemExit(main())

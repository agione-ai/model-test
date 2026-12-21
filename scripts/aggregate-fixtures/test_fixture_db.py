from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from fixture_db import FIXTURES, update_fixtures


class FixtureDbTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name, 'benchmark.db')
        here = Path(__file__).resolve().parent
        bundled = here / 'test-support/migration'
        migrations = bundled if bundled.is_dir() else here.parent.parent / 'src/main/resources/db/migration'
        with closing(sqlite3.connect(self.db)) as con:
            for path in sorted(migrations.glob('V*.sql'), key=lambda p: int(p.name[1:].split('__')[0])):
                con.executescript(path.read_text())
            self.builtins = con.execute('SELECT mocker_code,model FROM model_mocker ORDER BY mocker_code').fetchall()

    def test_replay_and_rollback(self):
        self.assertEqual(update_fixtures(self.db, 'plan')['missing'], len(FIXTURES))
        self.assertEqual(update_fixtures(self.db, 'apply')['created'], len(FIXTURES))
        self.assertEqual(update_fixtures(self.db, 'apply')['created'], 0)
        self.assertEqual(update_fixtures(self.db, 'verify')['matched'], len(FIXTURES))
        self.assertEqual(update_fixtures(self.db, 'rollback')['removed'], len(FIXTURES))
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute('SELECT mocker_code,model FROM model_mocker ORDER BY mocker_code').fetchall(), self.builtins)

    def test_collision_rolls_back_prior_inserts(self):
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("UPDATE model_mocker SET mocker_code='91003' WHERE mocker_code='0001'")
        with self.assertRaises(ValueError):
            update_fixtures(self.db, 'apply')
        with closing(sqlite3.connect(self.db)) as con:
            self.assertEqual(con.execute("SELECT mocker_code FROM model_mocker WHERE mocker_code LIKE '91%'").fetchall(), [('91003',)])

    def test_missing_database_never_created(self):
        missing = self.db.parent / 'missing.db'
        with self.assertRaises(sqlite3.OperationalError):
            update_fixtures(missing, 'apply')
        self.assertFalse(missing.exists())

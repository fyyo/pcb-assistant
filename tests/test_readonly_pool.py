"""Tests for SQLite read-only performance pragmas and scoped connection pooling."""
from __future__ import annotations

from contextlib import closing
import sqlite3
import unittest

from pcb_assistant.catalog.common import (
    connect_readonly,
    readonly_connection_pool,
)
from tests.phase6_test_fixtures import SyntheticCatalogTestCase


class ReadOnlyConnectionPoolTests(SyntheticCatalogTestCase):
    def test_readonly_pragmas_and_write_protection(self):
        with closing(connect_readonly(self.catalog)) as conn:
            self.assertEqual(conn.execute("PRAGMA query_only").fetchone()[0], 1)
            self.assertEqual(conn.execute("PRAGMA temp_store").fetchone()[0], 2)
            self.assertLessEqual(conn.execute("PRAGMA cache_size").fetchone()[0], -1000)
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("DELETE FROM metadata")

    def test_pool_reuses_thread_local_connection_and_releases_on_exit(self):
        with readonly_connection_pool():
            with closing(connect_readonly(self.catalog)) as first:
                raw_first = first._conn
                self.assertEqual(first.execute("SELECT 1").fetchone()[0], 1)
            with closing(connect_readonly(self.catalog)) as second:
                self.assertIs(second._conn, raw_first)
                self.assertEqual(second.execute("PRAGMA query_only").fetchone()[0], 1)

        # After leaving pool scope, underlying connection must be closed cleanly.
        with self.assertRaises(sqlite3.ProgrammingError):
            raw_first.execute("SELECT 1")


if __name__ == "__main__":
    unittest.main()

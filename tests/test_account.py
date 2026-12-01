"""Pruebas de la cuenta sobre una BD temporal (no tocan el PC)."""

from __future__ import annotations

from tests import _isolation  # noqa: F401

import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swl import account  # noqa: E402


class AccountTest(unittest.TestCase):
    def test_hash_format(self) -> None:
        h = account.pz_hash("Prueba123")
        self.assertEqual(len(h), 60)
        self.assertTrue(h.startswith("$2a$12$O/BFHoDFPrfFaNPAACmWpu"))
        self.assertEqual(h, account.pz_hash("Prueba123"))

    def test_write_new_db_and_update(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            db = os.path.join(t, "db", "ServerListSteam.db")
            h1 = account.pz_hash("a")
            account.write_game_account("Spanish World", "spanishworld.ddns.net", 16261, "Pepe", h1, True, db)
            self.assertTrue(account.game_account_present("spanishworld.ddns.net", 16261, "Pepe", db))
            h2 = account.pz_hash("b")
            account.write_game_account("Spanish World", "spanishworld.ddns.net", 16261, "Pepe", h2, True, db)
            con = sqlite3.connect(db)
            try:
                self.assertEqual(con.execute("select count(*) from server").fetchone()[0], 1)
                rows = con.execute("select username, password, isSavePassword from account").fetchall()
            finally:
                con.close()
            self.assertEqual(rows, [("Pepe", h2, 1)])

    def test_validate(self) -> None:
        self.assertIsNotNone(account.validate("", "x"))
        self.assertIsNotNone(account.validate("Pepe", ""))
        self.assertIsNone(account.validate("Pepe", "x"))


if __name__ == "__main__":
    unittest.main()

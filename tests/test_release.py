"""Contrato de la versión preparada para publicar."""

from __future__ import annotations

import pathlib
import unittest

from tests import _isolation  # noqa: F401
from swl import __version__


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ReleaseTest(unittest.TestCase):
    def test_version_and_player_notes(self) -> None:
        self.assertEqual(__version__, "1.2.11")
        notes = (ROOT / "notas" / "v1.2.0.md").read_text(encoding="utf-8")
        for text in ("estado del servidor", "cuenta atrás", "avisos", "mantenimiento", "actualización de mods"):
            self.assertIn(text, notes.lower())
        self.assertNotIn("telemetr", notes.lower())

    def test_documentation_covers_status_and_key_model(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("## Estado del servidor", readme)
        self.assertIn("clave maestra", security.lower())
        self.assertIn("clave de estado", security.lower())

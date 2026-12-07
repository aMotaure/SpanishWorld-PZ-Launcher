"""Punto de entrada del launcher: ficha -> escena 3D. El indice de ficheros se crea una sola vez."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from .build import Builder
from .icons import item_icon
from . import names
from .resolver import Index, media_roots

class AvatarService:
    def __init__(self, cfg: dict):
        self._traits = None
        self._cfg = cfg
        self._builder: Builder | None = None
        self._lock = threading.Lock()
        self._warming = False

    def _index(self) -> Index:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SpanishWorldLauncher"
        return Index.cached(media_roots(self._cfg), base / "avatar-index.json")

    def prepare(self) -> None:
        with self._lock:
            if self._builder is None:
                self._builder = Builder(self._index())

    def warm(self) -> None:
        with self._lock:
            if self._builder is not None or self._warming:
                return
            self._warming = True

        def run() -> None:
            try:
                self.prepare()
            finally:
                with self._lock:
                    self._warming = False

        threading.Thread(target=run, daemon=True, name="avatar-index").start()

    def item_name(self, full: str) -> str:
        with self._lock:
            if self._builder is None:
                self._builder = Builder(self._index())
            return self._builder.index.display_name(full)

    def item_icon(self, full: str) -> dict | None:
        self.prepare()
        with self._lock:
            return item_icon(self._builder.index, media_roots(self._cfg), full)

    def translate(self, ficha: dict) -> None:
        """Deja la ropa y los rasgos de la ficha en español y solo con lo que interesa ver."""
        self.prepare()
        with self._lock:
            if self._traits is None:
                self._traits = names.trait_tables(media_roots(self._cfg))
            if ficha.get("rasgos"):
                ficha["rasgos"] = names.traits(ficha["rasgos"], self._traits)
            worn = ficha.get("prendas") or ficha.get("ropa") or []
            if worn:
                ficha["ropa"] = names.clothes(worn, self._builder.index)

    def scene(self, ficha: dict) -> dict:
        worn = ficha.get("prendas") or ficha.get("ropa") or []
        if not worn and not ficha.get("aspecto"):
            return {"ok": False, "error": "sin_ropa"}
        with self._lock:
            if self._builder is None:
                self._builder = Builder(self._index())
            return {"ok": True, **self._builder.scene(worn, ficha.get("aspecto"), ficha.get("equipo") or [])}

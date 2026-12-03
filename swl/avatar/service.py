"""Punto de entrada del launcher: ficha -> escena 3D. El indice de ficheros se crea una sola vez."""

from __future__ import annotations

import threading

from .build import Builder
from .resolver import Index, media_roots

class AvatarService:
    def __init__(self, cfg: dict):
        self._cfg = cfg
        self._builder: Builder | None = None
        self._lock = threading.Lock()

    def scene(self, ficha: dict) -> dict:
        worn = ficha.get("prendas") or ficha.get("ropa") or []
        if not worn:
            return {"ok": False, "error": "sin_ropa"}
        with self._lock:
            if self._builder is None:
                self._builder = Builder(Index(media_roots(self._cfg)))
            return {"ok": True, **self._builder.scene(worn, ficha.get("aspecto"))}

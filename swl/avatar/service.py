"""Punto de entrada del launcher: ficha -> escena 3D. El indice de ficheros se crea una sola vez."""

from __future__ import annotations

import threading

from .build import Builder
from .resolver import Index, media_roots

POSES = {"quieto": "Bob_Idle", "andar": "Bob_Walk", "correr": "Bob_Run", "saludar": "Bob_EmoteWaveHi",
         "militar": "Bob_EmoteSalute_Formal", "aplaudir": "Bob_EmoteClap", "pulgar": "Bob_EmoteThumbsUp",
         "hombros": "Bob_EmoteShrug", "manos": "Bob_EmoteSurrender", "sentado": "Bob_SitGround_Idle"}


class AvatarService:
    def __init__(self, cfg: dict):
        self._cfg = cfg
        self._builder: Builder | None = None
        self._lock = threading.Lock()

    def scene(self, ficha: dict, pose: str = "quieto") -> dict:
        worn = ficha.get("prendas") or ficha.get("ropa") or []
        if not worn:
            return {"ok": False, "error": "sin_ropa"}
        with self._lock:
            if self._builder is None:
                self._builder = Builder(Index(media_roots(self._cfg)))
            anim = POSES.get(pose, POSES["quieto"])
            middle = 0 if pose in ("quieto", "sentado") else self._builder.length(anim) // 2
            return {"ok": True, **self._builder.scene(worn, ficha.get("aspecto"), anim, middle)}

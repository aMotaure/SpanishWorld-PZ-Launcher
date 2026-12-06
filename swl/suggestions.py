from __future__ import annotations

import base64
import hashlib
import json
import re
import mimetypes
import os
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

MAX_RESPONSE = 2 * 1024 * 1024
MAX_IMAGE = 300 * 1024
IMAGE_HOSTS = {"i.ytimg.com", "images.steamusercontent.com", "steamuserimages-a.akamaihd.net", "shared.fastly.steamstatic.com"}


class Client:
    def __init__(self, base_url: str, username: str, pwd_hash: str, timeout: float = 6, cache: Path | None = None):
        self.base_url, self.username, self._hash, self.timeout = base_url.rstrip("/"), username, pwd_hash, timeout
        self.cache = cache

    def _saved(self, path: str, extra: dict | None = None):
        """Si el servicio no responde, lo ultimo que se vio de esa pagina."""
        value = self._post(path) if extra is None else self._post(path, extra)
        if self.cache is None or value is None:
            return value
        key = json.dumps([self.username.casefold(), path, extra], ensure_ascii=False)
        target = self.cache / (hashlib.sha256(key.encode("utf-8")).hexdigest() + ".json")
        try:
            if value.get("error") in {"rate_limited", "unavailable"}:
                return json.loads(target.read_text(encoding="utf-8")) if target.is_file() else value
            if "error" not in value and value.get("result", "ok") == "ok":
                self.cache.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError):
            pass
        return value

    def _post(self, path: str, extra: dict | None = None):
        parts = urlsplit(self.base_url)
        if parts.scheme != "https" or not parts.netloc:
            return None
        body = {"username": self.username, "hash": self._hash}
        body.update(extra or {})
        req = urllib.request.Request(self.base_url + path, json.dumps(body, separators=(",", ":")).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/json",
                                              "User-Agent": "SpanishWorldLauncher"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                return None
            value = json.loads(raw)
            return value if isinstance(value, dict) else None
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                try:
                    body = json.loads(exc.read(4096))
                    reason = body.get("error") or body.get("result")
                    if isinstance(reason, str) and re.fullmatch(r"[\w\-]{1,40}", reason):
                        return {"error": reason}
                except Exception:
                    pass
            return {"error": "rate_limited" if exc.code == 429 else "unavailable"}
        except Exception:
            return {"error": "unavailable"}

    def list(self): return self._saved("/v1/mods/lista")
    def propose(self, url): return self._post("/v1/mods/proponer", {"url": url})
    def vote(self, mod_id, vote): return self._post("/v1/mods/votar", {"id": mod_id, "voto": vote})
    def comment(self, mod_id, text): return self._post("/v1/mods/comentar", {"id": mod_id, "texto": text})
    def state(self, mod_id, state, reason): return self._post("/v1/mods/estado", {"id": mod_id, "estado": state, "motivo": reason})
    def delete(self, mod_id=None, comment_id=None):
        return self._post("/v1/mods/borrar", {"id": mod_id} if mod_id is not None else {"comentario_id": comment_id})
    def ranking(self): return self._saved("/v1/clasificacion")
    def profile(self, player): return self._saved("/v1/ficha", {"jugador": player})
    def visibility(self, show): return self._post("/v1/ficha/visibilidad", {"mostrar": bool(show)})
    def clothes_visibility(self, show): return self._post("/v1/ficha/visibilidad", {"ropa": bool(show)})
    def rules(self): return self._saved("/v1/normas")
    def online(self): return self._post("/v1/conectados")
    def news(self): return self._saved("/v1/novedades")


def preview_data_url(url: str, cache: Path | None = None) -> str | None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in IMAGE_HOSTS:
        return None
    cache = cache or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SpanishWorldLauncher" / "miniaturas"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / hashlib.sha256(url.encode()).hexdigest()
    try:
        if target.is_file() and target.stat().st_size <= MAX_IMAGE:
            raw = target.read_bytes(); mime = mimetypes.guess_type(parts.path)[0] or "image/jpeg"
        else:
            req = urllib.request.Request(url, headers={"User-Agent": "SpanishWorldLauncher"})
            with urllib.request.urlopen(req, timeout=6) as response:
                final_url = response.geturl()
                if not isinstance(final_url, str) or urlsplit(final_url).hostname not in IMAGE_HOSTS:
                    return None
                raw = response.read(MAX_IMAGE + 1); mime = response.headers.get("Content-Type", "image/jpeg").split(";")[0]
            if len(raw) > MAX_IMAGE or mime not in {"image/jpeg", "image/png", "image/webp"}: return None
            target.write_bytes(raw)
        return "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")
    except (OSError, ValueError):
        return None

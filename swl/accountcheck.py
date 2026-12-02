from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlsplit


MAX_BYTES = 2048


def check(url: str, username: str, pwd_hash: str, timeout: float = 5) -> dict | None:
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.netloc:
            return None
        data = json.dumps({"username": username, "hash": pwd_hash}, separators=(",", ":")).encode("utf-8")
        request = urllib.request.Request(url, data=data, method="POST", headers={
            "Content-Type": "application/json", "Accept": "application/json",
            "User-Agent": "SpanishWorldLauncher",
        })
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return None
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict) or value.get("result") not in {"ok", "bad_password", "no_user"}:
            return None
        if value["result"] == "ok":
            hours = value.get("hours")
            if not isinstance(hours, (int, float)) or isinstance(hours, bool) or hours < 0:
                return None
            return {"result": "ok", "hours": float(hours)}
        return {"result": value["result"]}
    except Exception:  # noqa: BLE001
        return None

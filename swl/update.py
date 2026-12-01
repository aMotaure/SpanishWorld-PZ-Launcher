"""Actualizacion automatica del .exe desde los releases de GitHub.

1. En segundo plano: mira el ultimo release; si su version es mayor, baja el .exe y su .sig.
2. Solo se acepta si la firma Ed25519 del mantenedor cubre (version + sha256 del fichero).
   Sin firma valida no se instala nada (aunque alguien controle la cuenta de GitHub).
3. Queda en %LOCALAPPDATA%\\SpanishWorldLauncher\\update\\. Se aplica al pulsar "Actualizar ahora" o al abrir el
   launcher la proxima vez: el exe en marcha se renombra a .old (Windows lo permite) y el
   nuevo ocupa su sitio. El .old se borra en el siguiente arranque.
Solo actua en el .exe compilado y si su carpeta admite escritura.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import __version__, trust

REPO = "aMotaure/SpanishWorld-PZ-Launcher"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
EXE_ASSET = "SpanishWorldLauncher.exe"
MAX_EXE = 150 * 1024 * 1024
_DOWNLOAD_HOSTS = {"github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
USER_AGENT = "SpanishWorldLauncher"


@dataclass
class Pending:
    version: str
    path: str


def parse_version(text: str) -> tuple[int, ...] | None:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def current_exe() -> str | None:
    """Ruta del .exe compilado, o None si se ejecuta desde el codigo fuente."""
    return os.path.abspath(sys.executable) if getattr(sys, "frozen", False) else None


def _download_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpanishWorldLauncher", "update")


def _paths(exe: str) -> tuple[str, str, str]:
    """(.exe nuevo y su firma, en la carpeta interna del launcher; .old junto al exe para poder renombrar)."""
    d = _download_dir()
    return os.path.join(d, "SpanishWorldLauncher.exe.new"), os.path.join(d, "SpanishWorldLauncher.exe.new.sig"), exe + ".old"


def clean_env() -> dict[str, str]:
    """Entorno para abrir otra instancia del .exe: sin las variables del onefile en marcha. Si se heredan,
    el nuevo usa la carpeta temporal del viejo, que se borra al cerrarse (interfaz en blanco con 404)."""
    env = {k: v for k, v in os.environ.items() if not (k.startswith("_PYI_") or k.startswith("_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def _get(url: str, limit: int) -> bytes:
    host = urllib.parse.urlparse(url).hostname or ""
    if not url.startswith("https://") or not (url.startswith(API_LATEST) or host in _DOWNLOAD_HOSTS):
        raise ValueError("URL no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"
                                               if host in _DOWNLOAD_HOSTS else "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        final = urllib.parse.urlparse(r.geturl()).hostname or ""
        if final not in _DOWNLOAD_HOSTS and final != "api.github.com":
            raise ValueError("redireccion no permitida")
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("descarga demasiado grande")
    return data


def _sig_file_ok(exe_bytes: bytes, sig_text: str) -> str | None:
    """Fichero .sig = 'version\\nfirma_base64'. Devuelve la version si la firma vale para estos bytes."""
    lines = [x.strip() for x in sig_text.strip().splitlines() if x.strip()]
    if len(lines) != 2 or not parse_version(lines[0]):
        return None
    digest = hashlib.sha256(exe_bytes).hexdigest()
    return lines[0] if trust.verify_exe(lines[0], digest, lines[1]) else None


def _marker() -> str:
    return os.path.join(_download_dir(), "en_prueba.json")


def cleanup() -> None:
    """Borra el .old. Solo cuando la version nueva ya ha demostrado que funciona (mark_healthy)."""
    exe = current_exe()
    if exe and os.path.exists(_paths(exe)[2]):
        try:
            os.remove(_paths(exe)[2])
        except OSError:
            pass


def mark_healthy() -> None:
    """La interfaz ha arrancado y ha pedido datos: la actualizacion es buena."""
    try:
        if os.path.exists(_marker()):
            os.remove(_marker())
    except OSError:
        pass
    cleanup()


def check_rollback() -> str | None:
    """Al arrancar: si la version nueva ya fallo 2 veces sin llegar a la interfaz, vuelve a la anterior (.old)
    y la abre. Devuelve la version a la que se ha vuelto, o None."""
    exe = current_exe()
    if not exe or not os.path.exists(_marker()):
        return None
    try:
        with open(_marker(), encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    m["intentos"] = int(m.get("intentos", 0)) + 1
    old = _paths(exe)[2]
    if m["intentos"] <= 2 or not os.path.exists(old):
        with open(_marker(), "w", encoding="utf-8") as f:
            json.dump(m, f)
        return None
    try:
        bad = exe + ".fallida"
        if os.path.exists(bad):
            os.remove(bad)
        os.replace(exe, bad)
        os.replace(old, exe)
        os.remove(_marker())
    except OSError:
        return None
    subprocess.Popen([exe] + sys.argv[1:], close_fds=True, cwd=os.path.dirname(exe), env=clean_env())
    return str(m.get("desde", "anterior"))


def check_and_download(current: str = __version__) -> Pending | None:
    """Baja y verifica una version mas nueva. None si no hay, si falla algo o si no se puede escribir."""
    exe = current_exe()
    cur = parse_version(current)
    if not exe or not cur or not os.access(os.path.dirname(exe), os.W_OK):
        return None
    info = json.loads(_get(API_LATEST, 2 * 1024 * 1024).decode("utf-8"))
    ver = parse_version(str(info.get("tag_name", "")))
    if not ver or ver <= cur or info.get("draft") or info.get("prerelease"):
        return None
    assets = {a.get("name"): a.get("browser_download_url", "") for a in info.get("assets", [])}
    if EXE_ASSET not in assets or EXE_ASSET + ".sig" not in assets:
        return None
    sig_text = _get(assets[EXE_ASSET + ".sig"], 4096).decode("ascii", "replace")
    data = _get(assets[EXE_ASSET], MAX_EXE)
    signed = _sig_file_ok(data, sig_text)
    if not signed or parse_version(signed) != ver:
        return None
    new, new_sig, _ = _paths(exe)
    os.makedirs(os.path.dirname(new), exist_ok=True)
    with open(new, "wb") as f:
        f.write(data)
    with open(new_sig, "w", encoding="ascii", newline="\n") as f:
        f.write(sig_text.strip() + "\n")
    return Pending(signed, new)


def pending(current: str = __version__) -> Pending | None:
    """Actualizacion ya descargada y valida (se vuelve a verificar la firma antes de usarla)."""
    exe = current_exe()
    if not exe:
        return None
    new, new_sig, _ = _paths(exe)
    if not (os.path.isfile(new) and os.path.isfile(new_sig)):
        return None
    with open(new, "rb") as f:
        data = f.read(MAX_EXE + 1)
    with open(new_sig, encoding="ascii", errors="replace") as f:
        signed = _sig_file_ok(data, f.read())
    cur = parse_version(current)
    if not signed or not cur or parse_version(signed) <= cur:  # type: ignore[operator]
        for p in (new, new_sig):
            try:
                os.remove(p)
            except OSError:
                pass
        return None
    return Pending(signed, new)


def apply_and_restart(p: Pending) -> bool:
    """Cambia el .exe por el nuevo y lo abre. True si hay que cerrar este proceso."""
    exe = current_exe()
    if not exe:
        return False
    new, new_sig, old = _paths(exe)
    try:
        if os.path.exists(old):
            os.remove(old)
        os.replace(exe, old)
        try:
            shutil.move(new, exe)  # puede estar en otro disco que el exe
        except OSError:
            os.replace(old, exe)
            raise
        os.remove(new_sig)
    except OSError:
        return False
    try:
        os.makedirs(os.path.dirname(_marker()), exist_ok=True)
        with open(_marker(), "w", encoding="utf-8") as f:
            json.dump({"desde": __version__, "a": p.version, "intentos": 0}, f)
    except OSError:
        pass
    subprocess.Popen([exe] + sys.argv[1:], close_fds=True, cwd=os.path.dirname(exe), env=clean_env())
    return True

"""Cuenta del servidor guardada igual que la guarda el juego (Build 42).

El juego guarda favoritos y cuentas en %USERPROFILE%\\Zomboid\\db\\ServerListSteam.db
(SQLite, tablas server y account). La contrasena va como
PZcrypt.hash(ServerWorldDatabase.encrypt(pw)) = bcrypt(md5hex(pw)) con la sal fija
del juego. El launcher nunca guarda la contrasena en claro.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import sqlite3

PZ_SALT = b"$2a$12$O/BFHoDFPrfFaNPAACmWpu"

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS server (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 name TEXT NOT NULL,
 ip TEXT NOT NULL,
 port INTEGER NOT NULL,
 serverPassword TEXT,
 description TEXT,
 mods TEXT,
 icon BLOB,
 banner BLOB,
 panelBackground BLOB,
 screenBackground BLOB,
 lastOnline TEXT,
 lastDataUpdate TEXT
)""",
    """CREATE TABLE IF NOT EXISTS account (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 serverId INTEGER NOT NULL,
 playerFirstAndLastName  TEXT,
 username TEXT NOT NULL,
 password TEXT,
 isSavePassword INTEGER DEFAULT 0,
 isUseSteamRelay INTEGER DEFAULT 0,
 authType INTEGER DEFAULT 1,
 icon BLOB,
 timePlayed INTEGER DEFAULT 0,
 lastLogon TEXT,
 FOREIGN KEY (serverId) REFERENCES server (id)
)""",
]


def db_path() -> str:
    return os.path.join(os.path.expanduser("~"), "Zomboid", "db", "ServerListSteam.db")


def pz_hash(password: str) -> str:
    import bcrypt

    md5 = hashlib.md5(password.encode("utf-8")).hexdigest()
    return bcrypt.hashpw(md5.encode("ascii"), PZ_SALT).decode("ascii")


def settings_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpanishWorldLauncher", "settings.json")


def load_settings() -> dict:
    try:
        with open(settings_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data: dict) -> None:
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def get_pwd_hash(st: dict) -> str | None:
    """El hash da acceso a la cuenta tal cual (el juego lo manda al servidor): se guarda con DPAPI."""
    tok = st.get("pwd_hash_dpapi")
    if not tok:
        return None
    try:
        from . import dpapi

        return dpapi.unprotect(tok).decode("ascii")
    except (OSError, ValueError):
        return None


def set_pwd_hash(st: dict, pwd_hash: str) -> None:
    from . import dpapi

    st["pwd_hash_dpapi"] = dpapi.protect(pwd_hash.encode("ascii"))
    st.pop("pwd_hash", None)


def validate(username: str, password: str) -> str | None:
    if not username.strip():
        return "Escribe un nombre de usuario."
    if len(username.strip()) > 32:
        return "El nombre de usuario es demasiado largo."
    if not password:
        return "Escribe una contraseña."
    return None


def write_game_account(name: str, host: str, port: int, username: str, pwd_hash: str,
                       remember: bool, path: str | None = None) -> None:
    """Crea o actualiza el servidor y la cuenta en la BD del juego (con el juego cerrado)."""
    path = path or db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    try:
        for stmt in SCHEMA:
            con.execute(stmt)
        row = con.execute("SELECT id FROM server WHERE ip = ? AND port = ?", (host, port)).fetchone()
        if row:
            server_id = row[0]
            con.execute("UPDATE server SET name = ? WHERE id = ?", (name, server_id))
        else:
            cur = con.execute(
                "INSERT INTO server (name, ip, port, serverPassword, description) VALUES (?, ?, ?, ?, ?)",
                (name, host, port, "", ""))
            server_id = cur.lastrowid
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        acc = con.execute("SELECT id FROM account WHERE serverId = ? AND username = ?",
                          (server_id, username)).fetchone()
        if acc:
            con.execute("UPDATE account SET password = ?, isSavePassword = ?, authType = 1, lastLogon = ?"
                        " WHERE id = ?", (pwd_hash, 1 if remember else 0, now, acc[0]))
        else:
            con.execute(
                "INSERT INTO account (serverId, username, password, isSavePassword, isUseSteamRelay, authType,"
                " timePlayed, lastLogon) VALUES (?, ?, ?, ?, 0, 1, 0, ?)",
                (server_id, username, pwd_hash, 1 if remember else 0, now))
        con.commit()
    finally:
        con.close()


def game_account_present(host: str, port: int, username: str, path: str | None = None) -> bool:
    path = path or db_path()
    if not os.path.isfile(path):
        return False
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            row = con.execute(
                "SELECT a.password FROM account a JOIN server s ON s.id = a.serverId"
                " WHERE s.ip = ? AND s.port = ? AND a.username = ?", (host, port, username)).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return False
    return bool(row and row[0])

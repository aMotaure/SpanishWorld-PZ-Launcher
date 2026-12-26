"""SpanishWorld PZ Launcher: ventana pywebview + puente con el motor (swl)."""

from __future__ import annotations

import concurrent.futures
import datetime
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
import webbrowser

import webview

from swl import approvals
from swl.avatar.service import AvatarService
from swl.avatar import names
from swl.backup import BackupSession
from swl import (__version__, account, accountcheck, collection, config, diag, flow, gamewatch, i18n_out, launch, modorder, ram, suggestions,
                 repair, serverquery, serverstatus, steam, support, system_info, update, viewpoint, zombiebuddy)

APP_TITLE = "SpanishWorld PZ Launcher"
MIN_COMMIT_GB = 18  # memoria comprometida libre que necesita el juego con toda la coleccion (medido 30/11-01/12)
USERNAME_RE = re.compile(r"[A-Za-z0-9_.\- ]{1,32}")
_CTRL = re.compile(r"[\x00-\x1f\x7f<>]")


def clean(text: object, limit: int = 300) -> str:
    """Texto de fuera (titulos del Workshop, errores, rutas) antes de mandarlo a la interfaz."""
    return _CTRL.sub("", str(text))[:limit]


def resource(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def log_path() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpanishWorldLauncher", "launcher.log")


def write_log(line: str) -> None:
    try:
        os.makedirs(os.path.dirname(log_path()), exist_ok=True)
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {line}\n")
    except OSError:
        pass


class Api:
    def __init__(self) -> None:
        st = account.load_settings()
        self._cfg, self._cfg_origin = config.load(last_seen=int(st.get("config_seq", 0) or 0))
        if int(self._cfg.get("sequence", 0)) > int(st.get("config_seq", 0) or 0):
            st["config_seq"] = int(self._cfg["sequence"])
            account.save_settings(st)
        self._server_info: tuple[float, serverquery.ServerInfo | None] = (0.0, None)
        self._server_rules: tuple[float, dict[str, str] | None] = (0.0, None)
        self._window: webview.Window | None = None
        self._lock = threading.Lock()
        self._sys: system_info.SystemInfo | None = None
        self._progress: dict = self._empty_progress()
        self._repair: dict = {"running": False, "items": [], "summary": ""}
        self._viewpoint: dict = {"running": False, "finished": False, "ok": None, "error": None,
                                 "done": 0, "total": 0, "mb": 0}
        self._confirmed = False
        self._cancel = False
        self._titles: dict[str, str] = {}
        self._update: update.Pending | None = None
        self._watch: gamewatch.LaunchWatch | None = None
        self._menu: tuple[list[str], list[str]] | None = None
        self._healthy = False
        self._fullscreen = False
        self._user_full = False
        self._news_urls: set[str] = set()
        self._avatar: AvatarService | None = None
        self._pending_jars: dict[str, approvals.JarEntry] = {}
        self._status = serverstatus.load_cache(self._cfg) if "status" in self._cfg else None
        self._status_source = "cache" if self._status is not None else "local"
        self._status_failure: str | None = None
        self._account_check: dict | None = None
        write_log(f"inicio v{__version__} config {self._cfg_origin}")
        if "status" in self._cfg:
            threading.Thread(target=self._status_thread, daemon=True).start()

    def _status_thread(self) -> None:
        while True:
            self._refresh_status()
            time.sleep(30)

    def _refresh_status(self) -> None:
        status, source = serverstatus.fetch(self._cfg)
        reason = serverstatus.fetch_error()
        with self._lock:
            self._status, self._status_source = status, source
        if reason != self._status_failure:
            if reason:
                write_log(f"estado: {reason}")
            self._status_failure = reason

    def _update_thread(self) -> None:
        import time

        time.sleep(5)
        write_log("interfaz " + ("ok" if os.path.isfile(resource("ui", "index.html")) else "NO ENCONTRADA"))
        try:
            p = update.check_and_download()
            if p:
                self._update = p
                write_log(f"actualizacion {p.version} descargada y verificada")
        except Exception as exc:  # noqa: BLE001
            write_log(f"actualizacion: no se pudo comprobar ({exc})")

    # ---------- estado ----------
    def _empty_progress(self) -> dict:
        return {"running": False, "finished": False, "ok": None, "error": None, "failed_step": None,
                "percent": 0, "steps": [{"key": k, "status": "pending", "detail": ""} for k, _ in flow.STEPS],
                "waiting_subscription": False, "mods": {"done": 0, "total": 0, "missing": []}, "log": []}

    def _system(self) -> system_info.SystemInfo:
        if self._sys is None:
            self._sys = system_info.collect()
        return self._sys

    def _menu_matches(self, libs: list[str]) -> bool:
        """default.txt tiene la lista del menu (calculada una vez por sesion: lee todos los mod.info)."""
        try:
            if self._menu is None:
                self._menu = modorder.plan_menu(self._cfg["server_mods"], self._cfg, libs)[:2]
            menu, drop = self._menu
            if not steam.is_game_running():
                modorder.fix_viewpoint_order(BackupSession())
            cur = modorder.read_current()
            return cur == modorder.merged(menu, cur, drop)
        except Exception:  # noqa: BLE001
            write_log("menu: " + traceback.format_exc())
            return False

    def get_state(self) -> dict:
        if not self._healthy:  # la interfaz ha arrancado y pide datos: la version es buena
            self._healthy = True
            update.mark_healthy()
        try:
            st = account.load_settings()
            si = self._system()
            steam_path = steam.get_steam_path()
            libs = steam.get_libraries(steam_path)
            game = st.get("game_dir") if st.get("game_dir") and steam.is_valid_game_dir(st["game_dir"]) \
                else steam.find_game(libs)
            plan = ram.recommend(si.ram_gb, self._cfg)
            cur = None
            zb_ok, zb_ver = False, None
            if game:
                try:
                    xms, xmx, _n = ram.current(game)
                    if xms and xmx:
                        cur = {"xms": xms // 1024, "xmx": xmx // 1024}
                except (OSError, ValueError):
                    pass
            if st.get("xms") and st.get("xmx") and not ram.validate(st["xms"], st["xmx"], plan):
                cur = {"xms": st["xms"], "xmx": st["xmx"]}
            if game:
                zs = zombiebuddy.status(game, libs, self._cfg)
                zb_ok, zb_ver = zs.installed, zs.installed_version
            srv = self._cfg["server"]
            has_account = bool(st.get("username") and st.get("pwd_hash_dpapi"))
            mods_ok = bool(st.get("last_install_ok"))
            order_ok = self._menu_matches(libs) if self._cfg.get("server_mods") else True
            gpu = si.gpus[0] if si.gpus else None
            cores, threads = system_info.cpu_threads()
            disk_free = disk_total = None
            try:
                du = shutil.disk_usage(game or os.path.expanduser("~"))
                disk_free, disk_total = round(du.free / 1024 ** 3), round(du.total / 1024 ** 3)
            except OSError:
                pass
            return {
                "version": __version__, "lang": st.get("lang"), "first_run": not st.get("lang"),
                "account_check": self._account_check,
                "suggestions_available": "account_check" in self._cfg,
                "community_available": "account_check" in self._cfg,
                "crash": support.last_crash(game, float(st.get("crash_seen", 0) or 0)),
                "update": {"ready": self._update is not None,
                           "version": self._update.version if self._update else None},
                "system": {"cpu": si.cpu, "gpu": gpu.name if gpu else "?", "vram_gb": gpu.vram_gb if gpu else None,
                           "ram_gb": si.ram_gb, "os": si.os,
                           "disk_free_gb": disk_free, "disk_total_gb": disk_total,
                           "cpu_cores": cores, "cpu_threads": threads},
                "game": {"found": bool(game), "path": game, "running": steam.is_game_running(),
                         "auto": not (st.get("game_dir") and steam.is_valid_game_dir(st["game_dir"]))},
                "steam": {"running": steam.is_steam_running()},
                "zb": {"installed": zb_ok, "version": zb_ver},
                "ram": {"recommended": {"xms": plan.xms_gb, "xmx": plan.xmx_gb}, "options": ram.options(plan),
                        "current": cur, "max": plan.max_allowed_gb, "low_ram": plan.low_ram_warning},
                "textures": {"compress": not st.get("sin_compresion")},
                "mods": {"total": self._progress["mods"]["total"], "done": self._progress["mods"]["done"]},
                "account": {"username": st.get("username", ""), "remember": bool(st.get("remember", True)),
                            "has_password": bool(st.get("pwd_hash_dpapi"))},
                "ready_to_play": bool(game and zb_ok and mods_ok and order_ok),
                "has_account": has_account,
                "install_running": self._progress["running"],
                "server": self._server_state(srv),
                "links": self._cfg.get("links", {}),
            }
        except Exception as e:  # noqa: BLE001
            write_log("get_state: " + traceback.format_exc())
            return {"error": str(e)}

    def _server_state(self, srv: dict) -> dict:
        import time

        ts, info = self._server_info
        if time.monotonic() - ts > 30:
            info = serverquery.query(srv["host"], int(srv["port"]), timeout=1.5)
            self._server_info = (time.monotonic(), info)
        expected = str(srv.get("steam_id") or "")
        genuine = (str(info.steam_id) == expected) if (info is not None and expected
                                                         and serverquery.persistent_id(info.steam_id)) else None
        result = {"name": srv["name"], "host": srv["host"], "port": srv["port"],
                  "online": None if info is None else True,
                  "players": None if info is None else info.players,
                  "max_players": None if info is None else info.max_players,
                  "verified": genuine}
        status = self._status
        if status is not None:
            data = status.data
            server = data["server"]
            result.update({"online": server["state"] in ("up", "maintenance"),
                           "players": server["players"], "max_players": server["max_players"],
                           "state": server["state"], "since": server["since"],
                           "next_restart_at": data["restart"]["next_at"],
                           "maintenance": data["maintenance"], "notices": data["notices"],
                           "game_version": server["game_version"], "mod_count": server["mod_count"],
                           "pending": data["mods"]["pending"], "loaded_at": data["mods"]["loaded_at"],
                           "source": self._status_source, "age_s": status.age_s})
            return result
        rules_at, rules = self._server_rules
        if time.monotonic() - rules_at > 300:
            rules = serverquery.rules(srv["host"], int(srv["port"]), timeout=1.5)
            self._server_rules = (time.monotonic(), rules)
        restart = serverstatus.next_restart(datetime.datetime.now(datetime.timezone.utc), [0, 6, 12, 18])
        result.update({"state": "up" if info is not None else "down",
                       "next_restart_at": restart.isoformat().replace("+00:00", "Z"),
                       "maintenance": {"active": False, "until": None, "message": None}, "notices": [],
                       "game_version": (rules or {}).get("version"),
                       "mod_count": (int((rules or {})["modCount"])
                                     if str((rules or {}).get("modCount", "")).isdigit() else None),
                       "pending": [], "source": "local", "age_s": 0})
        return result

    def get_server(self) -> dict:
        try:
            return self._server_state(self._cfg["server"])
        except Exception as exc:  # noqa: BLE001
            write_log("get_server: " + traceback.format_exc())
            return {"error": str(exc)}

    def set_language(self, lang: str) -> dict:
        st = account.load_settings()
        st["lang"] = "en" if lang == "en" else "es"
        account.save_settings(st)
        return {"ok": True}

    # ---------- instalacion ----------
    def start_install(self, opts: dict | None = None) -> dict:
        opts = opts if isinstance(opts, dict) else {}
        with self._lock:
            if self._progress["running"]:
                return {"ok": False, "error": "Ya hay una instalación en marcha."}
            plan = ram.recommend(self._system().ram_gb, self._cfg)
            try:
                xms = int(opts.get("xms") or plan.xms_gb)
                xmx = int(opts.get("xmx") or plan.xmx_gb)
            except (TypeError, ValueError):
                return {"ok": False, "error": "Valores de memoria no válidos."}
            err = ram.validate(xms, xmx, plan)
            if err:
                return {"ok": False, "error": err}
            # La ruta NO se acepta desde la interfaz: o la detectada en Steam (None) o la elegida
            # por el jugador en el dialogo nativo de choose_game_dir (guardada en settings).
            game_dir = account.load_settings().get("game_dir")
            self._progress = self._empty_progress()
            self._progress["running"] = True
            self._confirmed = False
            self._cancel = False
        threading.Thread(target=self._install_thread, args=(xms, xmx, game_dir), daemon=True).start()
        return {"ok": True}

    def _set_step(self, key: str, status: str, detail: str) -> None:
        with self._lock:
            for s in self._progress["steps"]:
                if s["key"] == key:
                    s["status"], s["detail"] = status, detail
            done = sum(1 for s in self._progress["steps"] if s["status"] == "done")
            extra = 0.0
            m = self._progress["mods"]
            if key == "collection" and status == "running" and m["total"]:
                extra = m["done"] / m["total"]
            self._progress["percent"] = int(100 * (done + extra) / len(flow.STEPS))
            if key != "collection" or status != "running":
                self._progress["waiting_subscription"] = False

    def _mods_progress(self, done: int, total: int, missing: list[str]) -> None:
        if missing and not all(w in self._titles for w in missing):
            self._titles.update(collection.titles([w for w in missing if w not in self._titles]))
        with self._lock:
            self._progress["mods"] = {"done": done, "total": total,
                                      "missing": [{"id": w, "name": clean(self._titles.get(w, w), 120)} for w in missing]}
            self._progress["waiting_subscription"] = bool(missing)
            self._progress["percent"] = int(100 * (1 + (done / total if total else 0)) / len(flow.STEPS))

    def _install_thread(self, xms: int, xmx: int, game_dir: str | None) -> None:
        ctx = flow.Context(
            cfg=self._cfg, opts=flow.Options(xms_gb=xms, xmx_gb=xmx, game_dir=game_dir),
            progress=self._set_step, cancelled=lambda: self._cancel,
            confirmed_subscribed=lambda: self._confirmed, mods_progress=self._mods_progress)
        try:
            ok = flow.run(ctx)
        except Exception as e:  # noqa: BLE001
            write_log("install: " + traceback.format_exc())
            ok = False
            ctx.log.append(f"ERROR: {e}")
        failed = next((s for s in self._progress["steps"] if s["status"] == "error"), None)
        with self._lock:
            self._progress.update({"running": False, "finished": True, "ok": ok,
                                   "error": failed["detail"] if failed else (None if ok else "Error inesperado"),
                                   "failed_step": failed["key"] if failed else None,
                                   "percent": 100 if ok else self._progress["percent"],
                                   "waiting_subscription": False, "log": list(ctx.log)})
        st = account.load_settings()
        st["last_install_ok"] = ok
        st["last_install"] = datetime.datetime.now().isoformat(timespec="seconds")
        if ok:
            st["xms"], st["xmx"] = xms, xmx
        account.save_settings(st)
        for line in ctx.log:
            write_log("install: " + line)

    def save_ram(self, xms, xmx) -> dict:
        """Fija la memoria elegida: se guarda en el launcher y se escribe en el juego."""
        try:
            xms, xmx = int(xms), int(xmx)
            plan = ram.recommend(self._system().ram_gb, self._cfg)
            error = ram.validate(xms, xmx, plan)
            if error:
                return {"ok": False, "error": error}
            st = account.load_settings()
            st["xms"], st["xmx"] = xms, xmx
            account.save_settings(st)
            game = st.get("game_dir")
            if not (game and steam.is_valid_game_dir(game)):
                game = steam.find_game(steam.get_libraries(steam.get_steam_path()))
            if game:
                ram.apply(game, xms, xmx, BackupSession())
            write_log(f"ram fijada: {xms}-{xmx} GB")
            return {"ok": True, "applied": bool(game)}
        except Exception as exc:  # noqa: BLE001
            write_log("save_ram: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def save_textures(self, compress) -> dict:
        try:
            st = account.load_settings()
            st["sin_compresion"] = not bool(compress)
            account.save_settings(st)
            launch.apply_textures(bool(compress), BackupSession())
            write_log("texturas: " + ("con" if compress else "sin") + " compresion")
            return {"ok": True, "running": steam.is_game_running()}
        except Exception as exc:  # noqa: BLE001
            write_log("save_textures: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def get_progress(self) -> dict:
        with self._lock:
            return dict(self._progress)

    def confirm_subscribed(self) -> dict:
        self._confirmed = True
        return {"ok": True}

    def cancel_install(self) -> dict:
        self._cancel = True
        return {"ok": True}

    def open_collection(self) -> dict:
        collection.open_in_steam(self._cfg["collection_id"])
        return {"ok": True}

    # ---------- cuenta y jugar ----------
    def save_account(self, username: str, password: str, remember: bool = True) -> dict:
        if not isinstance(username, str) or not isinstance(password, str) or len(password) > 128:
            return {"ok": False, "error": "Datos no válidos."}
        username = username.strip()
        if not USERNAME_RE.fullmatch(username):
            return {"ok": False, "error": "El usuario solo puede tener letras, números, espacios, '_', '-' y '.', "
                                          "hasta 32 caracteres."}
        st = account.load_settings()
        old_hash = account.get_pwd_hash(st)
        if not password and st.get("username") == username and old_hash:
            pwd_hash = old_hash
        else:
            err = account.validate(username, password or "")
            if err:
                return {"ok": False, "error": err}
            pwd_hash = account.pz_hash(password)
        st.update({"username": username, "remember": bool(remember)})
        account.set_pwd_hash(st, pwd_hash)
        account.save_settings(st)
        if steam.is_game_running():
            return {"ok": True, "warning": "Se aplicará la próxima vez que abras el juego desde el launcher."}
        srv = self._cfg["server"]
        try:
            account.write_game_account(srv["name"], srv["host"], int(srv["port"]), username, pwd_hash, bool(remember))
        except Exception as e:  # noqa: BLE001
            write_log("save_account: " + traceback.format_exc())
            return {"ok": False, "error": f"No se pudo guardar en el juego: {e}"}
        return {"ok": True}

    def check_account(self) -> dict | None:
        cfg = self._cfg.get("account_check")
        if not cfg:
            return None
        if cfg.get("from_status") is True:
            max_age = int(self._cfg.get("status", {}).get("max_age_s", 0))
            if self._status is None or self._status.age_s > max_age:
                return None
            base_url = self._status.data.get("account_url")
            if not base_url:
                return None
            url = base_url + "/v1/cuenta"
        else:
            url = cfg["url"]
        st = account.load_settings()
        pwd_hash = account.get_pwd_hash(st)
        if not (st.get("username") and pwd_hash):
            return None
        result = accountcheck.check(url, st["username"], pwd_hash)
        self._account_check = result
        return result

    def _suggestions_client(self):
        cfg = self._cfg.get("account_check")
        if not cfg:
            return None
        base = self._status.data.get("account_url") if cfg.get("from_status") is True and self._status else cfg.get("url", "")
        if base.endswith("/v1/cuenta"):
            base = base[:-len("/v1/cuenta")]
        st = account.load_settings(); pwd_hash = account.get_pwd_hash(st)
        if not (base and st.get("username") and pwd_hash):
            return None
        cache = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SpanishWorldLauncher" / "comunidad"
        return suggestions.Client(base, st["username"], pwd_hash, cache=cache)

    def suggestions_list(self):
        client = self._suggestions_client()
        if not client:
            return {"error": "no_account"}
        value = client.list()
        if not value:
            return {"error": "unavailable"}
        if value.get("result") in {"bad_password", "no_user"}:
            return {"error": value["result"]}
        mods = value.get("mods", [])
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            previews = pool.map(lambda mod: suggestions.preview_data_url(str(mod.get("preview_url", ""))), mods)
            for mod, preview in zip(mods, previews):
                mod["preview_data"] = preview
        return value

    def suggestions_propose(self, url):
        client = self._suggestions_client(); return client.propose(url) if client else {"error": "no_account"}

    def suggestions_vote(self, mod_id, vote):
        client = self._suggestions_client(); return client.vote(mod_id, vote) if client else {"error": "no_account"}

    def suggestions_comment(self, mod_id, text):
        client = self._suggestions_client(); return client.comment(mod_id, text) if client else {"error": "no_account"}

    def suggestions_state(self, mod_id, state, reason):
        client = self._suggestions_client(); return client.state(mod_id, state, reason) if client else {"error": "no_account"}

    def suggestions_delete(self, mod_id=None, comment_id=None):
        client = self._suggestions_client(); return client.delete(mod_id, comment_id) if client else {"error": "no_account"}

    def community_ranking(self):
        client = self._suggestions_client(); return client.ranking() if client else {"error": "no_account"}

    def community_profile(self, player):
        client = self._suggestions_client()
        if not client:
            return {"error": "no_account"}
        data = client.profile(clean(player, 48))
        ficha = (data or {}).get("ficha")
        if ficha and data.get("propia") and data.get("ropa_visible") is False:
            names.hide_clothes(ficha)
        if ficha:
            try:
                if self._avatar is None:
                    self._avatar = AvatarService(self._cfg)
                self._avatar.translate(ficha)
            except Exception:  # noqa: BLE001
                write_log("nombres de la ficha: " + traceback.format_exc())
        weapon = ((data or {}).get("ficha") or {}).get("arma_favorita")
        if weapon and re.fullmatch(r"\w+\.[\w\-]+", weapon.get("nombre", "")):
            try:
                if self._avatar is None:
                    self._avatar = AvatarService(self._cfg)
                full = weapon["nombre"]
                weapon["nombre"] = self._avatar.item_name(full)
                weapon["icono"] = self._avatar.item_icon(full)
            except Exception:  # noqa: BLE001
                write_log("nombre de arma: " + traceback.format_exc())
        return data

    def avatar_scene(self, player) -> dict:
        client = self._suggestions_client()
        if not client:
            return {"ok": False, "error": "no_account"}
        data = client.profile(clean(player, 48)) or {}
        ficha = data.get("ficha")
        if not ficha:
            return {"ok": False, "error": "sin_ficha"}
        if data.get("propia") and data.get("ropa_visible") is False:
            names.hide_clothes(ficha)
        try:
            if self._avatar is None:
                self._avatar = AvatarService(self._cfg)
            return self._avatar.scene(ficha)
        except Exception:  # noqa: BLE001
            write_log("avatar: " + traceback.format_exc())
            return {"ok": False, "error": "fallo"}

    def avatar_prepare(self) -> dict:
        try:
            if self._avatar is None:
                self._avatar = AvatarService(self._cfg)
            self._avatar.warm()
            return {"ok": True}
        except Exception:  # noqa: BLE001
            write_log("avatar: no se pudo iniciar el indice\n" + traceback.format_exc())
            return {"ok": False}

    def community_visibility(self, show):
        client = self._suggestions_client(); return client.visibility(bool(show)) if client else {"error": "no_account"}

    def community_clothes_visibility(self, show):
        client = self._suggestions_client(); return client.clothes_visibility(bool(show)) if client else {"error": "no_account"}

    def community_rules(self):
        client = self._suggestions_client(); return client.rules() if client else {"error": "no_account"}

    def community_online(self):
        client = self._suggestions_client(); return client.online() if client else {"error": "no_account"}

    def _server_jars(self) -> list[approvals.JarEntry]:
        libs = steam.get_libraries(steam.get_steam_path())
        ids = collection.items(self._cfg["collection_id"])
        dirs = {w: s.path for w, s in steam.workshop_status(libs, ids).items() if s.path}
        jars = approvals.collect_jars(dirs, set(self._cfg["zombiebuddy"]["workshop_ids"]))
        zomboid = os.path.join(os.path.expanduser("~"), "Zomboid")
        active = modorder.read_current()
        server = {m.lstrip("\\") for m in self._cfg.get("server_mods", [])}
        jars = viewpoint.only_needed(approvals.prefer_local(jars, zomboid), server, active)
        return jars + approvals.active_jars(libs, active, jars, zomboid)

    def _jar_cards(self, jars: list[approvals.JarEntry]) -> list[dict]:
        self._pending_jars = {j.jar_hash: j for j in jars}
        known = approvals.decisions()
        allow = self._cfg.get("approved_jars", {})
        out = [dict(approvals.info(j), verified=approvals.allowlisted(j, allow), current=known.get((j.mod_id, j.jar_hash)))
               for j in jars]
        self._news_urls.update(i["url"] for i in out)
        return out

    def _jars_to_ask(self) -> list[dict]:
        """Los jar sobre los que el jugador aun no ha decidido. Ante un fallo, nada: preguntara ZombieBuddy."""
        try:
            return self._jar_cards(approvals.undecided(self._server_jars()))
        except Exception:  # noqa: BLE001
            write_log("jars: " + traceback.format_exc())
            return []

    def review_jars(self) -> dict:
        """Vuelve a preguntar todos los jar, tambien los denegados."""
        try:
            jars = self._server_jars()
            forgotten = approvals.forget_denied(jars, BackupSession())
            return {"ok": True, "jars": self._jar_cards(jars), "forgotten": forgotten}
        except Exception as exc:  # noqa: BLE001
            write_log("review_jars: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def decide_jar(self, jar_hash: str, allow: bool) -> dict:
        jar = self._pending_jars.get(str(jar_hash))
        if jar is None:
            return {"ok": False}
        try:
            approvals.decide(jar, bool(allow), BackupSession())
        except Exception as exc:  # noqa: BLE001
            write_log("decide_jar: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}
        write_log(f"jar {jar.mod_id} {jar.jar_hash[:12]}: {'permitido' if allow else 'denegado'} por el jugador")
        self._pending_jars.pop(jar.jar_hash, None)
        return {"ok": True}

    # ---------- primera persona ----------
    def viewpoint_state(self) -> dict:
        try:
            libs = steam.get_libraries(steam.get_steam_path())
            return {"ok": True, "mods": viewpoint.state(libs, data_dir=self._vp_base())}
        except Exception as exc:  # noqa: BLE001
            write_log("viewpoint_state: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    @staticmethod
    def _vp_base() -> str:
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "SpanishWorldLauncher")

    def viewpoint_remove(self, workshop_id: str) -> dict:
        """Quita un mod que instaló el launcher (copia local); los suscritos en Steam no se pueden quitar desde fuera."""
        try:
            if steam.is_game_running():
                return {"ok": False, "error": "game_running"}
            ids = viewpoint.remove_local(self._vp_base(), str(workshop_id))
            current = modorder.read_current(None)
            if any(m in current for m in ids):
                modorder.write([m for m in current if m not in ids], BackupSession(), None, drop=ids)
            return {"ok": True, "removed": ids}
        except Exception as exc:  # noqa: BLE001
            write_log("viewpoint_remove: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def viewpoint_download(self, selected: list) -> dict:
        if not isinstance(selected, list):
            return {"ok": False, "error": "Datos no válidos."}
        if steam.is_game_running():
            return {"ok": False, "error": "game_running"}
        with self._lock:
            if self._viewpoint["running"]:
                return {"ok": False, "error": "busy"}
        try:
            libs = steam.get_libraries(steam.get_steam_path())
            mods = viewpoint.resolve([str(m) for m in selected])
            pending = viewpoint.missing(libs, mods)
            by_workshop = {m.workshop_id: m.mb for m in viewpoint.CATALOG if m.mod_id in mods}
            with self._lock:
                self._viewpoint = {"running": bool(pending), "finished": not pending, "ok": not pending,
                                   "error": None, "done": 0, "total": len(pending),
                                   "mb": sum(by_workshop[w] for w in pending)}
            if pending:
                threading.Thread(target=self._viewpoint_download_thread, args=(pending,), daemon=True).start()
            return {"ok": True, "missing": len(pending)}
        except Exception as exc:  # noqa: BLE001
            write_log("viewpoint_download: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def viewpoint_progress(self) -> dict:
        with self._lock:
            return dict(self._viewpoint)

    def _viewpoint_download_thread(self, workshop_ids: list[str]) -> None:
        base = self._vp_base()
        os.makedirs(base, exist_ok=True)
        download_root = tempfile.mkdtemp(prefix="viewpoint-", dir=base)
        try:
            executable = viewpoint.ensure_steamcmd(base)
            viewpoint.download(executable, download_root, workshop_ids,
                               lambda done, total: self._viewpoint_download_progress(done, total))
            viewpoint.remember_local(base, viewpoint.install_local(download_root, workshop_ids))
            with self._lock:
                self._viewpoint.update({"running": False, "finished": True, "ok": True,
                                        "done": len(workshop_ids), "error": None})
        except Exception as exc:  # noqa: BLE001
            code = str(exc) if str(exc).startswith("steamcmd_") else "steamcmd_failed"
            write_log("viewpoint_download: " + traceback.format_exc())
            with self._lock:
                self._viewpoint.update({"running": False, "finished": True, "ok": False, "error": code})
        finally:
            shutil.rmtree(download_root, ignore_errors=True)

    def _viewpoint_download_progress(self, done: int, total: int) -> None:
        with self._lock:
            self._viewpoint.update({"done": done, "total": total})

    def viewpoint_apply(self, selected: list) -> dict:
        try:
            if not isinstance(selected, list):
                return {"ok": False, "error": "Datos no válidos."}
            if steam.is_game_running():
                return {"ok": False, "error": "game_running"}
            libs = steam.get_libraries(steam.get_steam_path())
            mods = viewpoint.resolve([str(m) for m in selected])
            pending = set(viewpoint.missing(libs, mods))
            skipped = [m for m in mods if next(c.workshop_id for c in viewpoint.CATALOG if c.mod_id == m) in pending]
            mods = [m for m in mods if m not in skipped]
            if mods:
                st = account.load_settings()
                game = st.get("game_dir")
                if not (game and steam.is_valid_game_dir(game)):
                    game = steam.find_game(libs)
                if not (game and zombiebuddy.status(game, libs, self._cfg).installed):
                    return {"ok": False, "error": "no_zombiebuddy"}
            viewpoint.write(mods, BackupSession())
            write_log(f"primera persona: {len(mods)} mods activos")
            wids = [m.workshop_id for m in viewpoint.CATALOG if m.mod_id in mods]
            dirs = {w: s.path for w, s in steam.workshop_status(libs, wids).items() if s.path}
            jars = [j for j in approvals.collect_jars(dirs, set()) if j.mod_id in mods]
            jars = approvals.prefer_local(jars, os.path.join(os.path.expanduser("~"), "Zomboid"))
            return {"ok": True, "active": mods, "skipped": skipped, "jars": self._jar_cards(approvals.undecided(jars))}
        except Exception as exc:  # noqa: BLE001
            write_log("viewpoint_apply: " + traceback.format_exc())
            return {"ok": False, "error": str(exc)}

    def community_news(self) -> dict:
        client = self._suggestions_client()
        data = client.news() if client else {"error": "no_account"}
        pattern = re.compile(r"^https://(www\.)?(youtube\.com|youtu\.be|tiktok\.com|instagram\.com|discord\.gg)/[A-Za-z0-9_./?=&%@-]{1,200}$")
        items = []
        for item in (data or {}).get("items", [])[:6]:
            url = str(item.get("url", ""))
            if not pattern.match(url):
                continue
            self._news_urls.add(url)
            image = str(item.get("imagen", ""))
            items.append({"red": clean(item.get("red", ""), 12), "titulo": clean(item.get("titulo", ""), 120), "url": url,
                          "fecha": clean(item.get("fecha", ""), 10), "imagen": suggestions.preview_data_url(image) if image else None})
        return {"items": items}

    def alert_window(self) -> dict:
        """Parpadea el boton de la barra de tareas sin robar el foco."""
        try:
            import ctypes
            from ctypes import wintypes

            class FlashInfo(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                            ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]

            hwnd = ctypes.windll.user32.FindWindowW(None, APP_TITLE)
            if hwnd:
                info = FlashInfo(ctypes.sizeof(FlashInfo), hwnd, 0x2 | 0xC, 8, 0)
                ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
            ctypes.windll.user32.MessageBeep(0x40)
        except Exception:  # noqa: BLE001
            write_log("aviso: " + traceback.format_exc())
        return {"ok": True}

    def play(self, ignore_memory: bool = False, ignore_status: bool = False,
             confirm_no_user: bool = False) -> dict:
        asking = self._jars_to_ask()
        if asking:
            return {"ok": False, "error": "jar_approval", "jars": asking}
        free = system_info.commit_free_gb()
        if not ignore_memory and free is not None and free < MIN_COMMIT_GB:
            write_log(f"play: poca memoria libre ({free} GB de {MIN_COMMIT_GB}), se avisa")
            return {"ok": False, "error": "low_memory", "free_gb": free, "need_gb": MIN_COMMIT_GB}
        if (not ignore_status and self._status is not None and
                self._status.age_s <= int(self._cfg.get("status", {}).get("max_age_s", 0))):
            blocked = serverstatus.precheck(self._status)
            if blocked:
                write_log(f"play: aviso de estado {blocked['error']}")
                return {"ok": False, **blocked}
        st = account.load_settings()
        pwd_hash = account.get_pwd_hash(st)
        if not (st.get("username") and pwd_hash):
            return {"ok": False, "error": "need_account"}
        checked = self.check_account()
        if checked and checked["result"] == "bad_password":
            return {"ok": False, "error": "bad_password"}
        if checked and checked["result"] == "no_user" and not confirm_no_user:
            return {"ok": False, "error": "no_user"}
        if steam.is_game_running():
            return {"ok": False, "error": "El juego ya está abierto."}
        srv = self._cfg["server"]
        expected = str(srv.get("steam_id") or "")
        if expected:
            info = serverquery.query(srv["host"], int(srv["port"]))
            if info is not None and serverquery.persistent_id(info.steam_id) and str(info.steam_id) != expected:
                write_log(f"play: BLOQUEADO, SteamID del servidor {info.steam_id} != {expected}")
                return {"ok": False, "error": "El servidor que responde en esa dirección NO es Spanish World "
                                              "(identidad distinta). Por seguridad no se conecta. Avisa en Discord."}
        try:
            account.write_game_account(srv["name"], srv["host"], int(srv["port"]), st["username"], pwd_hash,
                                       bool(st.get("remember", True)))
            if modorder.ensure_mod(launch.AUTOLOGIN_MOD, BackupSession()):
                write_log("play: activado " + launch.AUTOLOGIN_MOD + " en default.txt")
            if launch.disable_focus_pause(BackupSession()):
                write_log("play: desactivado 'Pausar cuando se pierda el foco'")
            if "sin_compresion" in st:
                launch.apply_textures(not st["sin_compresion"], BackupSession())
            self._enable_diagnostics(st)
            launch.write_ticket(srv["name"], srv["host"], int(srv["port"]), st["username"], pwd_hash)
            launch.wipe_ticket_later()
        except Exception as e:  # noqa: BLE001
            write_log("play: " + traceback.format_exc())
            return {"ok": False, "error": str(e)}
        self._start_watch(st)
        return {"ok": True, "watch": True}

    def _enable_diagnostics(self, st: dict) -> None:
        """Nunca impide jugar: si no se puede escribir, se anota y se sigue."""
        try:
            game = st.get("game_dir")
            if not (game and steam.is_valid_game_dir(game)):
                game = steam.find_game(steam.get_libraries(steam.get_steam_path()))
            if game and diag.apply(game, BackupSession()):
                write_log("play: activado el registro de memoria")
        except Exception:  # noqa: BLE001
            write_log("diagnostico: " + traceback.format_exc())

    def _pre_launch(self, w: gamewatch.LaunchWatch) -> str | None:
        """Antes de abrir el juego: todos los mods de la coleccion al dia en Steam (si no, el juego se queda
        parado al conectar o el servidor rechaza la version). Luego lanza el juego. Devuelve un error o None."""
        steam_path = steam.get_steam_path()
        libs = steam.get_libraries(steam_path)
        try:
            ids = collection.items(self._cfg["collection_id"])
        except Exception as e:  # noqa: BLE001 - sin red se lanza igual: el juego lo comprobara al conectar
            write_log(f"play: no se pudo leer la coleccion ({e}), se lanza sin comprobar mods")
            ids = []
        t0, nudged = time.time(), False
        while ids:
            status = steam.workshop_status(libs, ids)
            missing = [i for i, s in status.items() if s.state == "missing"]
            pending = [i for i, s in status.items() if s.state != "ok"]
            w._set(mods_total=len(ids), mods_done=len(ids) - len(pending))
            if missing:
                write_log(f"play: faltan {len(missing)} mods de la coleccion: {', '.join(missing[:5])}")
                return "missing"
            if not pending:
                break
            if not nudged:
                write_log(f"play: {len(pending)} mods actualizandose en Steam, esperando")
                try:
                    os.startfile("steam://open/downloads")  # type: ignore[attr-defined]
                except OSError:
                    pass
                nudged = True
            if w._force:
                break
            if time.time() - t0 > 20 * 60:
                return "mods_timeout"
            time.sleep(3)
        error = self._wait_fresh(w, ids, libs, steam_path) if ids and not w._force else None
        if error:
            return error
        if self._jars_to_ask():
            return "jar_approval"  # Steam acaba de traer un jar nuevo: se pregunta antes de abrir el juego
        try:
            modorder.fix_viewpoint_order(BackupSession())
        except OSError:
            write_log("orden de Viewpoint: " + traceback.format_exc())
        launch.play(steam_path)
        write_log("play: lanzado")
        return None

    def _wait_fresh(self, w: gamewatch.LaunchWatch, ids: list[str], libs: list[str], steam_path: str | None) -> str | None:
        """Versiones reales del Workshop frente a las instaladas: si Steam va retrasado, se le empuja y, si no
        reacciona en 60 s, se reinicia Steam. Sin red no bloquea (el juego lo comprobara al conectar)."""
        from swl import freshness

        status = self._status
        if status is not None and status.age_s < 15 * 60:
            items = status.data["mods"]["items"]
            pending = set(status.data["mods"]["pending"])
            targets = {item: items[item][0] for item in ids if item in items}
            if targets:
                t0 = time.time()
                restarted = False
                while True:
                    have = freshness.installed_times(libs)
                    ahead = [item for item, loaded in targets.items() if item in pending and item in have and
                             have[item] > loaded]
                    if ahead:
                        w._set(next_restart_at=status.data["restart"]["next_at"])
                        return "server_updating"
                    late = [item for item, loaded in targets.items() if item in have and
                            loaded - have[item] > freshness.TOLERANCE_S]
                    w._set(phase="updating", mods_total=len(ids), mods_done=len(ids) - len(late))
                    if not late:
                        return None
                    if not restarted and time.time() - t0 > 60:
                        w._set(phase="restarting_steam")
                        steam.restart_steam(steam_path)
                        restarted = True
                        t0 = time.time() - 61
                    if w._force:
                        return None
                    if time.time() - t0 > 20 * 60:
                        return "mods_timeout"
                    time.sleep(3)
        try:
            real = freshness.workshop_updated(ids)
        except Exception as e:  # noqa: BLE001
            write_log(f"play: no se pudo consultar el Workshop ({e})")
            return None
        t0 = time.time()
        restarted = False
        while True:
            have = freshness.installed_times(libs)
            late = [i for i in ids if i in real and i in have and real[i] - have[i] > freshness.TOLERANCE_S]
            w._set(phase="updating", mods_total=len(ids), mods_done=len(ids) - len(late))
            if not late:
                return None
            if t0 and time.time() - t0 < 1:
                write_log(f"play: {len(late)} mods con version nueva en el Workshop que Steam no ha descargado: {', '.join(late[:5])}")
                try:
                    os.startfile("steam://open/downloads")  # type: ignore[attr-defined]
                except OSError:
                    pass
            if not restarted and time.time() - t0 > 60:
                write_log("play: Steam no descarga la version nueva, se reinicia Steam")
                w._set(phase="restarting_steam")
                steam.restart_steam(steam_path)
                restarted = True
                t0 = time.time() - 61
            if w._force:
                return None
            if time.time() - t0 > 20 * 60:
                return "mods_timeout"
            time.sleep(3)

    # ---------- pantalla de carga mientras arranca el juego ----------
    def _start_watch(self, st: dict) -> None:
        timings = dict(gamewatch.DEFAULT_TIMINGS)
        timings.update({k: float(v) for k, v in (st.get("launch_timings") or {}).items() if k in timings})
        self._watch = gamewatch.LaunchWatch(timings=timings, on_handoff=self._on_handoff, pre_launch=self._pre_launch)
        if self._status is not None:
            self._watch._set(next_restart_at=self._status.data["restart"]["next_at"])
        threading.Thread(target=self._watch.run, daemon=True).start()
        self._cover(True)

    def _cover(self, on: bool) -> None:
        """Launcher a pantalla completa mientras el juego carga oculto (sin "encima de todo": Alt+Tab libre)."""
        if not self._window:
            return
        try:
            if on != self._fullscreen and (on or not self._user_full):
                self._window.toggle_fullscreen()
                self._fullscreen = on
        except Exception:  # noqa: BLE001
            write_log("cover: " + traceback.format_exc())

    def _on_handoff(self, why: str) -> None:
        w = self._watch
        write_log(f"carga: relevo al juego ({why}) a los {w.snapshot()['elapsed'] if w else '?'} s")
        if w and why == "connecting":
            st = account.load_settings()
            old = st.get("launch_timings") or {}
            new = {k: round((float(old.get(k, v)) + v) / 2, 1) for k, v in w.measured().items()}
            st["launch_timings"] = {**old, **new}
            account.save_settings(st)
        if why != "connecting":
            launch.wipe_ticket()
        time.sleep(1.0)
        if w:
            w.reveal(take_focus=_launcher_in_front())
        win = self._window
        if not win:
            return
        try:
            win.destroy()  # cierra el launcher y libera su memoria para el juego
            write_log("relevo: launcher cerrado")
        except Exception:  # noqa: BLE001
            write_log("relevo destroy: " + traceback.format_exc())
            try:
                win.minimize()
            except Exception:  # noqa: BLE001
                pass
        threading.Timer(8.0, lambda: os._exit(0)).start()  # por si la ventana no llega a cerrarse

    def get_launch(self) -> dict:
        return self._watch.snapshot() if self._watch else {"status": "none"}

    def launch_show_game(self) -> dict:
        if self._watch:
            self._watch.force_show()
        return {"ok": True}

    def launch_restart_steam(self) -> dict:
        """Steam se quedo sin responder con los mods del servidor (01/12): se reinicia Steam y se vuelve a JUGAR."""
        import subprocess

        steam_path = steam.get_steam_path()
        exe = os.path.join(steam_path, "steam.exe") if steam_path else None
        if not exe or not os.path.isfile(exe):
            return {"ok": False, "error": "No encuentro Steam."}
        write_log("play: reiniciando Steam por mods sin responder")
        steam.restart_steam(steam_path)
        time.sleep(15)  # deja que Steam consulte el Workshop y ponga en cola lo que falte
        self._watch = None
        return self.play()

    def launch_back(self) -> dict:
        """Tras un fallo (el juego no arranca o se cierra): vuelve al launcher normal."""
        if self._watch:
            self._watch.reveal(take_focus=False)
        self._watch = None
        self._cover(False)
        return {"ok": True}

    def _reveal_game(self) -> None:
        """Si el launcher se cierra a mitad de carga, el juego no puede quedarse oculto."""
        if self._watch:
            self._watch.reveal(take_focus=False)

    # ---------- reparar y soporte ----------
    def start_repair(self) -> dict:
        with self._lock:
            if self._repair["running"] or self._progress["running"]:
                return {"ok": False}
            self._repair = {"running": True, "items": [], "summary": ""}
        threading.Thread(target=self._repair_thread, daemon=True).start()
        return {"ok": True}

    def _repair_thread(self) -> None:
        st = account.load_settings()

        def on_item(it: repair.Item) -> None:
            with self._lock:
                self._repair["items"].append({"check": clean(it.check, 80), "status": it.status,
                                              "detail": clean(it.detail, 400)})

        try:
            items = repair.run(self._cfg, st.get("xms"), st.get("xmx"), on_item)
            fixed = sum(1 for i in items if i.status == "fixed")
            errors = sum(1 for i in items if i.status == "error")
            parts: list[str] = []
            if fixed:
                parts.append("1 problema arreglado." if fixed == 1 else f"{fixed} problemas arreglados.")
            if errors:
                parts.append("1 cosa que tienes que revisar." if errors == 1
                             else f"{errors} cosas que tienes que revisar.")
            summary = " ".join(parts) if parts else "Todo está bien."
            if not errors:
                st = account.load_settings()
                st["last_install_ok"] = True
                account.save_settings(st)
        except Exception as e:  # noqa: BLE001
            write_log("repair: " + traceback.format_exc())
            summary = f"Error al reparar: {e}"
        with self._lock:
            self._repair["running"] = False
            self._repair["summary"] = summary
        for i in self._repair["items"]:
            write_log(f"repair: {i['status']} {i['check']}: {i['detail']}")

    def get_repair(self) -> dict:
        with self._lock:
            return {"running": self._repair["running"], "items": list(self._repair["items"]),
                    "summary": self._repair["summary"]}

    def collect_support_files(self) -> dict:
        try:
            st = self.get_state()
            report = "\n".join(f"{k}: {v}" for k, v in st.items() if k not in ("links",))
            if os.path.isfile(log_path()):
                with open(log_path(), encoding="utf-8", errors="replace") as f:
                    report += "\n\n--- launcher.log ---\n" + f.read()[-200_000:]
            folder, files = support.build_package(st.get("game", {}).get("path"), report)
            os.startfile(folder)  # type: ignore[attr-defined]
            return {"ok": True, "folder": folder, "files": files}
        except Exception as e:  # noqa: BLE001
            write_log("support: " + traceback.format_exc())
            return {"ok": False, "error": str(e), "folder": None, "files": []}

    # ---------- utilidades ----------
    def open_folder(self, path: str) -> dict:
        """Solo abre la carpeta de soporte (o dentro de ella): nada de rutas arbitrarias desde la interfaz."""
        if not isinstance(path, str):
            return {"ok": False}
        root = os.path.normcase(os.path.realpath(support.support_root()))
        real = os.path.normcase(os.path.realpath(path))
        if (real == root or real.startswith(root + os.sep)) and os.path.isdir(real):
            os.startfile(real)  # type: ignore[attr-defined]
            return {"ok": True}
        write_log(f"open_folder: rechazada una ruta fuera de soporte ({clean(path, 120)})")
        return {"ok": False}

    def open_workshop(self, ref: str) -> dict:
        """Ficha de un mod en el navegador; solo se aceptan ids del Workshop, nunca URLs ajenas."""
        found = re.search(r"(?:^|[?&]id=)(\d{5,12})(?:$|&)", str(ref))
        if not found:
            return {"ok": False}
        webbrowser.open(collection.page_url(found[1]))
        return {"ok": True}

    def open_url(self, url: str) -> dict:
        """Solo URLs exactas de la configuracion firmada (redes y coleccion)."""
        allowed = {u for u in self._cfg.get("links", {}).values() if isinstance(u, str) and u.startswith("https://")}
        allowed.add(collection.page_url(self._cfg["collection_id"]))
        allowed.update(self._news_urls)
        if isinstance(url, str) and url in allowed:
            webbrowser.open(url)
            return {"ok": True}
        write_log(f"open_url: rechazada ({clean(url, 120)})")
        return {"ok": False}

    def choose_game_dir(self) -> dict:
        if not self._window:
            return {"path": None}
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        path = res[0] if res else None
        if path and steam.is_valid_game_dir(path):
            st = account.load_settings()
            st["game_dir"] = path
            account.save_settings(st)
            return {"path": path}
        return {"path": None, "error": "En esa carpeta no está Project Zomboid." if path else None}

    def window_maximize(self) -> dict:
        if self._window:
            self._window.toggle_fullscreen()
            self._fullscreen = not self._fullscreen
            self._user_full = self._fullscreen
        return {"ok": True, "full": self._fullscreen}

    def window_minimize(self) -> dict:
        if self._window:
            self._window.minimize()
        return {"ok": True}

    def window_close(self) -> dict:
        self._reveal_game()
        if self._window:
            self._window.destroy()
        return {"ok": True}

    def dismiss_crash(self) -> dict:
        st = account.load_settings()
        st["crash_seen"] = time.time()  # vale para los hs_err de Zomboid y de la carpeta del juego
        account.save_settings(st)
        return {"ok": True}

    def get_update(self) -> dict:
        return {"ready": self._update is not None, "version": self._update.version if self._update else None}

    def apply_update(self) -> dict:
        if self._progress["running"] or self._repair["running"]:
            return {"ok": False, "error": "busy"}
        p = update.pending()
        if not p or not update.apply_and_restart(p):
            return {"ok": False, "error": "failed"}
        write_log(f"actualizando a {p.version}")
        if self._window:
            self._window.destroy()
        return {"ok": True}


_TEXT_KEYS = {"error", "warning", "detail", "summary", "check"}


def _localize(obj: object) -> object:
    """Si el jugador eligio ingles, traduce los textos del motor que van a la interfaz."""
    if isinstance(obj, dict):
        return {k: (i18n_out.to_en(v) if k in _TEXT_KEYS and isinstance(v, str) else
                    [i18n_out.to_en(x) if isinstance(x, str) else x for x in v] if k == "log" and isinstance(v, list)
                    else _localize(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_localize(x) for x in obj]
    return obj


def _launcher_in_front() -> bool:
    """True si la ventana activa es la del launcher (el jugador lo esta mirando)."""
    import ctypes

    u = ctypes.windll.user32
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value == os.getpid()


def _english_wrapper(fn):  # type: ignore[no-untyped-def]
    import functools

    @functools.wraps(fn)
    def inner(*a, **kw):  # type: ignore[no-untyped-def]
        res = fn(*a, **kw)
        if account.load_settings().get("lang") == "en":
            return _localize(res)
        return res
    return inner


for _name in ("start_install", "get_progress", "save_account", "play", "get_repair", "collect_support_files",
              "choose_game_dir"):
    setattr(Api, _name, _english_wrapper(getattr(Api, _name)))


def primary_screen():
    """El monitor principal es el que empieza en 0,0. Sin el, la ventana puede abrirse en cualquier sitio."""
    try:
        return next((x for x in webview.screens if x.x == 0 and x.y == 0), None)
    except Exception:  # noqa: BLE001
        write_log("pantallas: " + traceback.format_exc())
        return None


def main() -> None:
    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True  # los botones de la barra no arrastran
    if "--selftest" not in sys.argv:
        vuelta = update.check_rollback()
        if vuelta:
            write_log(f"actualizacion fallida: vuelta a la version {vuelta}")
            return
        try:
            p = update.pending()
            if p and update.apply_and_restart(p):
                write_log(f"actualizado a {p.version} al arrancar")
                return
        except Exception:  # noqa: BLE001
            write_log("actualizacion al arrancar: " + traceback.format_exc())
    api = Api()
    if "--selftest" not in sys.argv:
        threading.Thread(target=api._update_thread, daemon=True).start()
    try:
        import ctypes
        height = min(752, max(600, ctypes.windll.user32.GetSystemMetrics(1) - 48))
    except Exception:  # noqa: BLE001
        height = 700
    window = webview.create_window(
        APP_TITLE, url=resource("ui", "index.html"), js_api=api,
        width=round(height * 1100 / 752), height=height, resizable=False, frameless=True, easy_drag=False,
        background_color="#07040F", screen=primary_screen())
    api._window = window
    window.events.closed += api._reveal_game  # cerrar el launcher (o Alt+F4) nunca deja el juego oculto
    if "--selftest" in sys.argv:
        def selftest() -> None:
            import json
            import time

            time.sleep(6)
            try:
                window.evaluate_js(
                    "window.__swlST='pending';window.pywebview.api.get_state().then(s=>{window.__swlST="
                    "JSON.stringify({title:document.title,api:typeof window.pywebview.api.play,"
                    "ui:document.body.innerText.length,game:s.game&&s.game.found,zb:s.zb&&s.zb.installed,"
                    "err:s.error||null})}).catch(e=>{window.__swlST='ERR '+e});0")
                res = "pending"
                for _ in range(40):
                    time.sleep(0.5)
                    res = window.evaluate_js("window.__swlST")
                    if res != "pending":
                        break
                write_log("selftest: " + str(res))
                out = os.environ.get("SWL_SELFTEST_OUT")
                if out:
                    with open(out, "w", encoding="utf-8") as f:
                        f.write(json.dumps({"result": res}))
            except Exception:  # noqa: BLE001
                write_log("selftest: " + traceback.format_exc())
            window.destroy()

        window.events.loaded += lambda: threading.Thread(target=selftest, daemon=True).start()
    storage = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                           "SpanishWorldLauncher", "webview")
    if "--selftest" in sys.argv:
        storage = os.path.join(os.environ.get("TEMP") or os.path.dirname(log_path()),
                               f"SpanishWorldLauncher-selftest-{os.getpid()}")
    # La interfaz se sirve siempre desde la misma direccion local: sin esto, tras actualizar se ve la antigua.
    for cache in ("Cache", "Code Cache"):
        shutil.rmtree(os.path.join(storage, "EBWebView", "Default", cache), ignore_errors=True)
    webview.start(gui="edgechromium", debug="--debug" in sys.argv, private_mode=False, storage_path=storage)


if __name__ == "__main__":
    main()

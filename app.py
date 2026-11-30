"""SpanishWorld PZ Launcher: ventana pywebview + puente con el motor (swl)."""

from __future__ import annotations

import datetime
import os
import sys
import threading
import traceback
import webbrowser

import webview

from swl import (__version__, account, collection, config, flow, launch, modorder, ram, repair, steam,
                 support, system_info, zombiebuddy)

APP_TITLE = "SpanishWorld PZ Launcher"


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
        self._cfg, self._cfg_origin = config.load()
        self._window: webview.Window | None = None
        self._lock = threading.Lock()
        self._sys: system_info.SystemInfo | None = None
        self._progress: dict = self._empty_progress()
        self._repair: dict = {"running": False, "items": [], "summary": ""}
        self._confirmed = False
        self._cancel = False
        self._titles: dict[str, str] = {}
        write_log(f"inicio v{__version__} config {self._cfg_origin}")

    # ---------- estado ----------
    def _empty_progress(self) -> dict:
        return {"running": False, "finished": False, "ok": None, "error": None, "failed_step": None,
                "percent": 0, "steps": [{"key": k, "status": "pending", "detail": ""} for k, _ in flow.STEPS],
                "waiting_subscription": False, "mods": {"done": 0, "total": 0, "missing": []}, "log": []}

    def _system(self) -> system_info.SystemInfo:
        if self._sys is None:
            self._sys = system_info.collect()
        return self._sys

    def get_state(self) -> dict:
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
                zs = zombiebuddy.status(game, libs, self._cfg)
                zb_ok, zb_ver = zs.installed, zs.installed_version
            srv = self._cfg["server"]
            has_account = bool(st.get("username") and st.get("pwd_hash"))
            mods_ok = bool(st.get("last_install_ok"))
            order_ok = modorder.matches(self._cfg.get("server_mods") or []) if self._cfg.get("server_mods") else True
            gpu = si.gpus[0] if si.gpus else None
            cores, threads = system_info.cpu_threads()
            disk_free = disk_total = None
            try:
                import shutil

                du = shutil.disk_usage(game or os.path.expanduser("~"))
                disk_free, disk_total = round(du.free / 1024 ** 3), round(du.total / 1024 ** 3)
            except OSError:
                pass
            return {
                "version": __version__, "lang": st.get("lang"), "first_run": not st.get("lang"),
                "system": {"cpu": si.cpu, "gpu": gpu.name if gpu else "?", "vram_gb": gpu.vram_gb if gpu else None,
                           "ram_gb": si.ram_gb, "os": si.os,
                           "disk_free_gb": disk_free, "disk_total_gb": disk_total,
                           "cpu_cores": cores, "cpu_threads": threads},
                "game": {"found": bool(game), "path": game, "running": steam.is_game_running()},
                "steam": {"running": steam.is_steam_running()},
                "zb": {"installed": zb_ok, "version": zb_ver},
                "ram": {"recommended": {"xms": plan.xms_gb, "xmx": plan.xmx_gb}, "options": ram.options(plan),
                        "current": cur, "max": plan.max_allowed_gb, "low_ram": plan.low_ram_warning},
                "mods": {"total": self._progress["mods"]["total"], "done": self._progress["mods"]["done"]},
                "account": {"username": st.get("username", ""), "remember": bool(st.get("remember", True)),
                            "has_password": bool(st.get("pwd_hash"))},
                "ready_to_play": bool(game and zb_ok and mods_ok and order_ok),
                "has_account": has_account,
                "install_running": self._progress["running"],
                "server": {"name": srv["name"], "host": srv["host"], "port": srv["port"], "online": None},
                "links": self._cfg.get("links", {}),
            }
        except Exception as e:  # noqa: BLE001
            write_log("get_state: " + traceback.format_exc())
            return {"error": str(e)}

    def set_language(self, lang: str) -> dict:
        st = account.load_settings()
        st["lang"] = "en" if lang == "en" else "es"
        account.save_settings(st)
        return {"ok": True}

    # ---------- instalacion ----------
    def start_install(self, opts: dict | None = None) -> dict:
        opts = opts or {}
        with self._lock:
            if self._progress["running"]:
                return {"ok": False, "error": "Ya hay una instalación en marcha."}
            plan = ram.recommend(self._system().ram_gb, self._cfg)
            xms = int(opts.get("xms") or plan.xms_gb)
            xmx = int(opts.get("xmx") or plan.xmx_gb)
            err = ram.validate(xms, xmx, plan)
            if err:
                return {"ok": False, "error": err}
            game_dir = opts.get("game_dir") or account.load_settings().get("game_dir")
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
                                      "missing": [{"id": w, "name": self._titles.get(w, w)} for w in missing]}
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
        username = (username or "").strip()
        st = account.load_settings()
        if not password and st.get("username") == username and st.get("pwd_hash"):
            pwd_hash = st["pwd_hash"]
        else:
            err = account.validate(username, password or "")
            if err:
                return {"ok": False, "error": err}
            pwd_hash = account.pz_hash(password)
        st.update({"username": username, "pwd_hash": pwd_hash, "remember": bool(remember)})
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

    def play(self) -> dict:
        st = account.load_settings()
        if not (st.get("username") and st.get("pwd_hash")):
            return {"ok": False, "error": "need_account"}
        if steam.is_game_running():
            return {"ok": False, "error": "El juego ya está abierto."}
        srv = self._cfg["server"]
        try:
            account.write_game_account(srv["name"], srv["host"], int(srv["port"]), st["username"], st["pwd_hash"],
                                       bool(st.get("remember", True)))
            launch.play(steam.get_steam_path(), srv["host"], int(srv["port"]))
        except Exception as e:  # noqa: BLE001
            write_log("play: " + traceback.format_exc())
            return {"ok": False, "error": str(e)}
        write_log("play: lanzado")
        return {"ok": True}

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
                self._repair["items"].append({"check": it.check, "status": it.status, "detail": it.detail})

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
        if path and os.path.isdir(path):
            os.startfile(path)  # type: ignore[attr-defined]
            return {"ok": True}
        return {"ok": False}

    def open_url(self, url: str) -> dict:
        allowed = set(self._cfg.get("links", {}).values()) | {collection.page_url(self._cfg["collection_id"])}
        if url in allowed or url.startswith(("https://steamcommunity.com/", "https://github.com/")):
            webbrowser.open(url)
            return {"ok": True}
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

    def window_minimize(self) -> dict:
        if self._window:
            self._window.minimize()
        return {"ok": True}

    def window_close(self) -> dict:
        if self._window:
            self._window.destroy()
        return {"ok": True}


def main() -> None:
    api = Api()
    window = webview.create_window(
        APP_TITLE, url=resource("ui", "index.html"), js_api=api,
        width=1100, height=700, resizable=False, frameless=True, easy_drag=False,
        background_color="#07040F")
    api._window = window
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

        threading.Thread(target=selftest, daemon=True).start()
    webview.start(gui="edgechromium", debug="--debug" in sys.argv, private_mode=False,
                  storage_path=os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                                            "SpanishWorldLauncher", "webview"))


if __name__ == "__main__":
    main()

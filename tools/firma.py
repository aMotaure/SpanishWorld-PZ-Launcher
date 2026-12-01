"""Herramienta del MANTENEDOR (no va en el .exe): clave de firma y configuracion firmada.

  python tools/firma.py clave          crea la clave (una vez). Privada cifrada con DPAPI en
                                       %APPDATA%\\SpanishWorldLauncher-firma\\; imprime la publica.
  python tools/firma.py copia RUTA     exporta una copia de la privada cifrada con frase (PKCS#8)
                                       para guardarla fuera del PC (USB, gestor de contrasenas).
  python tools/firma.py jars           recalcula approved_jars con los jar de la coleccion que hay
                                       descargados en este PC (revisalos antes de firmar).
  python tools/firma.py firmar         sube "sequence", fecha y firma -> launcher_config.json.sig
  python tools/firma.py comprobar      verifica la firma actual con la clave publica del .exe
  python tools/firma.py exe vX.Y.Z     tras publicar un release: baja el .exe, comprueba que lo compilo
                                       GitHub Actions, lo firma y sube SpanishWorldLauncher.exe.sig
                                       (sin ese .sig los launchers NO se actualizan)

La clave privada NUNCA se copia al repositorio, a GitHub ni a ningun chat.
"""

from __future__ import annotations

import base64
import datetime
import getpass
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from swl import approvals, collection, dpapi, steam, trust  # noqa: E402

CFG = os.path.join(ROOT, "launcher_config.json")
SIG = CFG + ".sig"
KEY_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "SpanishWorldLauncher-firma")
KEY_FILE = os.path.join(KEY_DIR, "clave_privada.dpapi")


def _private_key():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if not os.path.isfile(KEY_FILE):
        sys.exit("No hay clave. Ejecuta primero: python tools/firma.py clave")
    with open(KEY_FILE, encoding="ascii") as f:
        raw = dpapi.unprotect(f.read())
    return Ed25519PrivateKey.from_private_bytes(raw)


def _public_b64(priv) -> str:
    from cryptography.hazmat.primitives import serialization

    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(pub).decode("ascii")


def cmd_clave() -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    if os.path.exists(KEY_FILE):
        sys.exit(f"Ya existe una clave en {KEY_FILE}. No se sobrescribe.")
    priv = Ed25519PrivateKey.generate()
    raw = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                             serialization.NoEncryption())
    os.makedirs(KEY_DIR, exist_ok=True)
    with open(KEY_FILE, "w", encoding="ascii") as f:
        f.write(dpapi.protect(raw))
    print("Clave creada y cifrada con tu usuario de Windows en:", KEY_FILE)
    print("Clave PUBLICA (va en swl/trust.py):", _public_b64(priv))
    print("Haz AHORA una copia de seguridad: python tools/firma.py copia <ruta en un USB>")


def cmd_copia(path: str) -> None:
    from cryptography.hazmat.primitives import serialization

    priv = _private_key()
    p1 = getpass.getpass("Frase para cifrar la copia (minimo 12 caracteres): ")
    if len(p1) < 12 or p1 != getpass.getpass("Repitela: "):
        sys.exit("Frase demasiado corta o no coincide.")
    pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.BestAvailableEncryption(p1.encode("utf-8")))
    with open(path, "wb") as f:
        f.write(pem)
    print("Copia cifrada guardada en", path, "- guardala fuera de este PC.")


def _load_cfg() -> dict:
    with open(CFG, encoding="utf-8") as f:
        return json.load(f)


def _save_cfg(cfg: dict) -> bytes:
    data = (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    with open(CFG, "wb") as f:
        f.write(data)
    return data


def cmd_jars() -> None:
    cfg = _load_cfg()
    libs = steam.get_libraries(steam.get_steam_path())
    ids = collection.items(cfg["collection_id"])
    status = steam.workshop_status(libs, ids)
    pend = [w for w, s in status.items() if s.state != "ok"]
    if pend:
        sys.exit(f"Hay {len(pend)} mods sin descargar o actualizandose en este PC: {pend[:5]}. Espera a Steam.")
    dirs = {w: s.path for w, s in status.items() if s.path}
    jars = approvals.collect_jars(dirs, set(cfg["zombiebuddy"]["workshop_ids"]))
    new = {}
    for j in jars:
        new.setdefault(j.mod_id, {"workshop_id": j.workshop_id, "sha256": []})
        new[j.mod_id]["sha256"].append(j.jar_hash)
    old = cfg.get("approved_jars", {})
    for mid, v in sorted(new.items()):
        before = set(old.get(mid, {}).get("sha256", []))
        tag = "IGUAL" if before == set(v["sha256"]) else ("NUEVO" if not before else "CAMBIA")
        print(f"  [{tag}] {mid} ({v['workshop_id']}) {', '.join(h[:12] for h in v['sha256'])}")
    for mid in sorted(set(old) - set(new)):
        print(f"  [SALE ] {mid}")
    cfg["approved_jars"] = new
    _save_cfg(cfg)
    print("approved_jars actualizado. Revisa los NUEVO/CAMBIA (que el mod sea de confianza) y luego: firmar")


def cmd_firmar() -> None:
    priv = _private_key()
    pub = _public_b64(priv)
    if pub not in trust.PUBLIC_KEYS:
        sys.exit("La clave publica de swl/trust.py no es la de esta clave privada.")
    cfg = _load_cfg()
    cfg["sequence"] = int(cfg.get("sequence", 0)) + 1
    cfg["signed_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = _save_cfg(cfg)
    sig = base64.b64encode(priv.sign(trust.SIGNATURE_DOMAIN + data)).decode("ascii")
    with open(SIG, "w", encoding="ascii", newline="\n") as f:
        f.write(sig + "\n")
    print(f"Firmada la secuencia {cfg['sequence']}. Sube launcher_config.json y launcher_config.json.sig.")


GH = r"C:\Program Files\GitHub CLI\gh.exe"
REPO = "aMotaure/SpanishWorld-PZ-Launcher"


def sign_exe_file(exe_path: str, version: str) -> str:
    """Texto del .sig de un exe: 'version\\nfirma'. La firma cubre version + sha256 del fichero."""
    import hashlib

    priv = _private_key()
    if _public_b64(priv) not in trust.PUBLIC_KEYS:
        sys.exit("La clave publica de swl/trust.py no es la de esta clave privada.")
    with open(exe_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    sig = base64.b64encode(priv.sign(trust.EXE_DOMAIN + trust.exe_message(version, digest))).decode("ascii")
    return f"{version}\n{sig}\n"


def cmd_exe(tag: str) -> None:
    """Baja el exe del release TAG, comprueba que lo compilo GitHub Actions, lo firma y sube el .sig."""
    import re
    import subprocess
    import tempfile

    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        sys.exit("uso: firma.py exe vX.Y.Z")
    gh = GH if os.path.isfile(GH) else "gh"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([gh, "release", "download", tag, "--repo", REPO, "-p", "SpanishWorldLauncher.exe", "-D", tmp],
                       check=True)
        exe = os.path.join(tmp, "SpanishWorldLauncher.exe")
        subprocess.run([gh, "attestation", "verify", exe, "--repo", REPO], check=True)
        sig_path = os.path.join(tmp, "SpanishWorldLauncher.exe.sig")
        with open(sig_path, "w", encoding="ascii", newline="\n") as f:
            f.write(sign_exe_file(exe, tag[1:]))
        subprocess.run([gh, "release", "upload", tag, sig_path, "--repo", REPO, "--clobber"], check=True)
    print(f"Firmado y subido SpanishWorldLauncher.exe.sig de {tag}. Los launchers se actualizaran al abrirse.")


def cmd_comprobar() -> None:
    with open(CFG, "rb") as f:
        data = f.read()
    with open(SIG, encoding="ascii") as f:
        ok = trust.verify(data, f.read())
    print("FIRMA VALIDA" if ok else "FIRMA NO VALIDA")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in {"clave", "copia", "jars", "firmar", "comprobar", "exe"}:
        sys.exit(__doc__)
    if a[0] == "exe":
        if len(a) < 2:
            sys.exit("uso: firma.py exe vX.Y.Z")
        cmd_exe(a[1])
    elif a[0] == "copia":
        if len(a) < 2:
            sys.exit("uso: firma.py copia RUTA")
        cmd_copia(a[1])
    else:
        {"clave": cmd_clave, "jars": cmd_jars, "firmar": cmd_firmar, "comprobar": cmd_comprobar}[a[0]]()

from tests import _isolation  # noqa: F401

import base64
import hashlib
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from swl import trust, update  # noqa: E402


def _keypair() -> tuple[Ed25519PrivateKey, str]:
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return priv, base64.b64encode(pub).decode("ascii")


def _sig_text(priv: Ed25519PrivateKey, data: bytes, version: str) -> str:
    msg = trust.EXE_DOMAIN + trust.exe_message(version, hashlib.sha256(data).hexdigest())
    return f"{version}\n{base64.b64encode(priv.sign(msg)).decode('ascii')}\n"


class UpdateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.priv, pub = _keypair()
        self.keys = mock.patch.object(trust, "PUBLIC_KEYS", (pub,))
        self.keys.start()
        self.tmp = tempfile.TemporaryDirectory()
        self.exe = os.path.join(self.tmp.name, "SpanishWorldLauncher.exe")
        with open(self.exe, "wb") as f:
            f.write(b"viejo")
        self.frozen = mock.patch.object(update, "current_exe", return_value=self.exe)
        self.frozen.start()
        self.dl = mock.patch.object(update, "_download_dir", return_value=os.path.join(self.tmp.name, "upd"))
        self.dl.start()
        os.makedirs(os.path.join(self.tmp.name, "upd"))

    def tearDown(self) -> None:
        self.dl.stop()
        self.frozen.stop()
        self.keys.stop()
        self.tmp.cleanup()

    def _put_pending(self, data: bytes, sig: str) -> None:
        new, new_sig, _ = update._paths(self.exe)
        with open(new, "wb") as f:
            f.write(data)
        with open(new_sig, "w", encoding="ascii") as f:
            f.write(sig)

    def test_versions(self) -> None:
        self.assertEqual(update.parse_version("v1.2.10"), (1, 2, 10))
        self.assertIsNone(update.parse_version("1.2"))
        self.assertIsNone(update.parse_version("v1.2.3-rc1"))

    def test_signature_is_bound_to_bytes_and_version(self) -> None:
        data = b"nuevo"
        sig = _sig_text(self.priv, data, "1.2.0")
        self.assertEqual(update._sig_file_ok(data, sig), "1.2.0")
        self.assertIsNone(update._sig_file_ok(b"otro", sig))
        self.assertIsNone(update._sig_file_ok(data, sig.replace("1.2.0", "9.9.9", 1)))
        other, _ = _keypair()
        self.assertIsNone(update._sig_file_ok(data, _sig_text(other, data, "1.2.0")))
        # una firma de configuracion no vale para un exe (dominio distinto)
        cfg_sig = base64.b64encode(self.priv.sign(trust.SIGNATURE_DOMAIN + trust.exe_message(
            "1.2.0", hashlib.sha256(data).hexdigest()))).decode("ascii")
        self.assertIsNone(update._sig_file_ok(data, f"1.2.0\n{cfg_sig}\n"))

    def test_pending_valid_and_apply(self) -> None:
        data = b"nuevo"
        self._put_pending(data, _sig_text(self.priv, data, "1.2.0"))
        p = update.pending("1.1.2")
        self.assertIsNotNone(p)
        with mock.patch.dict(os.environ, {"_PYI_APPLICATION_HOME_DIR": "x", "_MEIPASS2": "y"}),                 mock.patch.object(update.subprocess, "Popen") as popen:
            self.assertTrue(update.apply_and_restart(p))
            popen.assert_called_once()
            env = popen.call_args.kwargs["env"]
            self.assertEqual(env.get("PYINSTALLER_RESET_ENVIRONMENT"), "1")
            self.assertFalse(any(k.startswith("_PYI_") or k.startswith("_MEIPASS") for k in env))
        with open(self.exe, "rb") as f:
            self.assertEqual(f.read(), b"nuevo")
        self.assertTrue(os.path.exists(self.exe + ".old"))
        update.cleanup()
        self.assertFalse(os.path.exists(self.exe + ".old"))

    def test_rollback_after_two_failed_starts(self) -> None:
        data = b"nuevo"
        self._put_pending(data, _sig_text(self.priv, data, "1.2.0"))
        with mock.patch.object(update.subprocess, "Popen"):
            self.assertTrue(update.apply_and_restart(update.pending("1.1.2")))
            self.assertIsNone(update.check_rollback())  # 1.er arranque sin interfaz
            self.assertIsNone(update.check_rollback())  # 2.º
            self.assertEqual(update.check_rollback(), update.__version__)  # 3.º: vuelve
        with open(self.exe, "rb") as f:
            self.assertEqual(f.read(), b"viejo")
        self.assertTrue(os.path.exists(self.exe + ".fallida"))

    def test_healthy_keeps_new_version(self) -> None:
        data = b"nuevo"
        self._put_pending(data, _sig_text(self.priv, data, "1.2.0"))
        with mock.patch.object(update.subprocess, "Popen"):
            update.apply_and_restart(update.pending("1.1.2"))
        update.mark_healthy()
        self.assertIsNone(update.check_rollback())
        self.assertFalse(os.path.exists(self.exe + ".old"))
        with open(self.exe, "rb") as f:
            self.assertEqual(f.read(), b"nuevo")

    def test_pending_rejects_tampered_or_old(self) -> None:
        data = b"nuevo"
        self._put_pending(b"manipulado", _sig_text(self.priv, data, "1.2.0"))
        self.assertIsNone(update.pending("1.1.2"))
        self.assertFalse(os.path.exists(update._paths(self.exe)[0]))
        self._put_pending(data, _sig_text(self.priv, data, "1.1.0"))
        self.assertIsNone(update.pending("1.1.2"))

    def test_download_rejects_unsigned_release(self) -> None:
        release = {"tag_name": "v1.2.0", "assets": [
            {"name": "SpanishWorldLauncher.exe", "browser_download_url": "https://github.com/x/exe"}]}
        with mock.patch.object(update, "_get", return_value=__import__("json").dumps(release).encode()), \
                mock.patch.object(update.os, "access", return_value=True):
            self.assertIsNone(update.check_and_download("1.1.2"))

    def test_download_valid_release(self) -> None:
        import json

        data = b"nuevo"
        files = {
            update.API_LATEST: json.dumps({"tag_name": "v1.2.0", "assets": [
                {"name": "SpanishWorldLauncher.exe", "browser_download_url": "https://github.com/a/exe"},
                {"name": "SpanishWorldLauncher.exe.sig", "browser_download_url": "https://github.com/a/sig"}]}).encode(),
            "https://github.com/a/exe": data,
            "https://github.com/a/sig": _sig_text(self.priv, data, "1.2.0").encode(),
        }
        with mock.patch.object(update, "_get", side_effect=lambda url, limit: files[url]):
            p = update.check_and_download("1.1.2")
        self.assertIsNotNone(p)
        self.assertEqual(p.version, "1.2.0")
        self.assertIsNotNone(update.pending("1.1.2"))

    def test_url_allowlist(self) -> None:
        with self.assertRaises(ValueError):
            update._get("https://evil.example.com/x.exe", 10)
        with self.assertRaises(ValueError):
            update._get("http://github.com/x.exe", 10)


if __name__ == "__main__":
    unittest.main()

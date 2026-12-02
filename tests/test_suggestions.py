import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from swl import suggestions


class SuggestionsTests(unittest.TestCase):
    def test_post_no_registra_hash_y_valida_https(self):
        self.assertIsNone(suggestions.Client("http://x", "u", "secret").list())
        client = suggestions.Client("https://example.test", "u", "secret")
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"yo": {}, "mods": []}).encode()
        with mock.patch("urllib.request.urlopen", return_value=response) as opened:
            self.assertEqual(client.list()["mods"], [])
            body = json.loads(opened.call_args.args[0].data)
            self.assertEqual(body, {"username": "u", "hash": "secret"})

    def test_miniatura_solo_hosts_permitidos_y_300k(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(suggestions.preview_data_url("https://evil.test/a.jpg", Path(tmp)))
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b"abc"
            response.__enter__.return_value.headers = {"Content-Type": "image/jpeg"}
            response.__enter__.return_value.geturl.return_value = "https://images.steamusercontent.com/a.jpg"
            with mock.patch("urllib.request.urlopen", return_value=response):
                value = suggestions.preview_data_url("https://images.steamusercontent.com/a.jpg", Path(tmp))
            self.assertTrue(value.startswith("data:image/jpeg;base64,"))
            response.__enter__.return_value.geturl.return_value = "https://evil.test/a.jpg"
            with mock.patch("urllib.request.urlopen", return_value=response):
                self.assertIsNone(suggestions.preview_data_url("https://images.steamusercontent.com/b.jpg", Path(tmp)))
            response.__enter__.return_value.geturl.return_value = "https://images.steamusercontent.com/c.jpg"
            response.__enter__.return_value.read.return_value = b"x" * (300 * 1024 + 1)
            with mock.patch("urllib.request.urlopen", return_value=response):
                self.assertIsNone(suggestions.preview_data_url("https://images.steamusercontent.com/c.jpg", Path(tmp)))

    def test_cliente_comunidad_usa_rutas_autenticadas(self):
        client = suggestions.Client("https://example.test", "Ana", "hash")
        with mock.patch.object(client, "_post", return_value={"ok": True}) as post:
            client.ranking(); post.assert_called_with("/v1/clasificacion")
            client.profile("Ana"); post.assert_called_with("/v1/ficha", {"jugador": "Ana"})
            client.visibility(True); post.assert_called_with("/v1/ficha/visibilidad", {"mostrar": True})
            client.rules(); post.assert_called_with("/v1/normas")


if __name__ == "__main__":
    unittest.main()

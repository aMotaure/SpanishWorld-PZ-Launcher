import tempfile
import unittest
from unittest import mock
from pathlib import Path

from swl.avatar import rig, xfile
from swl.avatar.resolver import Index

X = """xof 0303txt 0032
Frame Raiz { FrameTransformMatrix { 1,0,0,0,0,1,0,0,0,0,1,0,0,2,0,1;; }
 Frame Hijo { FrameTransformMatrix { 1,0,0,0,0,1,0,0,0,0,1,0,3,0,0,1;; } } }
"""


class AvatarTest(unittest.TestCase):
    def test_la_jerarquia_del_x_acumula_posiciones(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.x"
            path.write_text(X, encoding="ascii")
            world = rig.pose(xfile.load(str(path)))
        self.assertEqual(rig.apply(world["Hijo"], [0, 0, 0]), [3.0, 2.0, 0.0])

    def test_inversa(self):
        m = rig.mul(rig.translation([1, 2, 3]), rig.euler([10, 20, 30]))
        back = rig.apply(rig.mul(rig.inverse(m), m), [4, 5, 6])
        for got, want in zip(back, [4, 5, 6]):
            self.assertAlmostEqual(got, want, places=6)

    def test_indice_persistente_se_reutiliza_si_las_raices_no_cambian(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "media"
            (root / "textures").mkdir(parents=True)
            (root / "textures" / "body.png").write_bytes(b"png")
            cache = Path(tmp) / "avatar-index.json"
            first = Index.cached([str(root)], cache)
            with mock.patch.object(Index, "_build", side_effect=AssertionError("reconstruido")):
                second = Index.cached([str(root)], cache)
        self.assertEqual(first.files, second.files)
        self.assertIn("textures/body.png", second.files)

    def test_indice_persistente_se_invalida_al_cambiar_fecha_de_una_raiz(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "media"
            (root / "textures").mkdir(parents=True)
            cache = Path(tmp) / "avatar-index.json"
            Index.cached([str(root)], cache)
            (root / "textures" / "new.png").write_bytes(b"png")
            root.touch()
            rebuilt = Index.cached([str(root)], cache)
        self.assertIn("textures/new.png", rebuilt.files)


if __name__ == "__main__":
    unittest.main()

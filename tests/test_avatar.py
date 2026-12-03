import tempfile
import unittest
from unittest import mock
from pathlib import Path

from swl.avatar import rig, xfile
from swl.avatar.build import Builder
from swl.avatar.resolver import Index
from swl.avatar.service import AvatarService

X = """xof 0303txt 0032
Frame Raiz { FrameTransformMatrix { 1,0,0,0,0,1,0,0,0,0,1,0,0,2,0,1;; }
 Frame Hijo { FrameTransformMatrix { 1,0,0,0,0,1,0,0,0,0,1,0,3,0,0,1;; } } }
"""


class AvatarTest(unittest.TestCase):
    def test_indice_suma_peinados_y_parsea_modelos_armas_y_attachments(self):
        with tempfile.TemporaryDirectory() as tmp:
            roots = []
            for number, style in enumerate(("VanillaHair", "ModHair")):
                root = Path(tmp) / str(number) / "media"
                (root / "hairStyles").mkdir(parents=True)
                (root / "hairStyles" / "hairStyles.xml").write_text(
                    f"<styles><male><name>{style}</name><model>{style}</model><texture>{style}</texture></male></styles>",
                    encoding="utf-8",
                )
                roots.append(str(root))
            root = Path(roots[-1])
            (root / "scripts").mkdir()
            (root / "scripts" / "weapons.txt").write_text("""module Mod {
                item Sword { WeaponSprite = SwordModel, }
                model SwordModel { mesh = weapons/Sword, texture = SwordTex, scale = 1.2,
                    attachment world { offset = 1 2 3, rotate = 4 5 6, }
                }
                model MaleBody {
                    attachment sword_back {
                        offset = .1 .2 .3,
                        rotate = 10 20 30,
                        bone = Bip01_BackPack,
                    }
                }
            }""", encoding="utf-8")
            (root / "lua" / "shared" / "NPCs").mkdir(parents=True)
            (root / "lua" / "shared" / "NPCs" / "AttachedLocations.lua").write_text(
                'group:getOrCreateLocation("Sword Back"):setAttachmentName("sword_back")', encoding="utf-8")
            index = Index(roots)
        self.assertEqual([x["name"] for x in index.hair_styles["hair"]], ["VanillaHair", "ModHair"])
        self.assertEqual(index.items["Mod.Sword"]["WeaponSprite"], "SwordModel")
        self.assertEqual(index.models["Mod.SwordModel"]["mesh"], "weapons/Sword")
        self.assertEqual(index.models["Mod.MaleBody"]["attachments"]["sword_back"]["bone"], "Bip01_BackPack")
        self.assertEqual(index.attached_locations["Sword Back"], "sword_back")

    def test_servicio_entrega_equipo_al_constructor(self):
        service = AvatarService({})
        service._builder = mock.Mock()
        service._builder.scene.return_value = {"parts": []}
        ficha = {"prendas": [{"id": "Base.Shirt"}], "aspecto": {"f": False},
                 "equipo": [{"id": "Base.Axe", "donde": "Axe Back"}]}
        service.scene(ficha)
        service._builder.scene.assert_called_once_with(ficha["prendas"], ficha["aspecto"], ficha["equipo"])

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

    def test_attachment_usa_orden_xyz_y_multiplica_el_attachment_propio(self):
        parent = {"offset": [0, 0.5, -0.1], "rotate": [90, 90, 0], "scale": 1}
        own = {"offset": [0.1, 0, 0], "rotate": [0, 0, 0], "scale": 1}
        matrix = Builder._attachment_pair(parent, own)
        # T * Rx * Ry * Rz: el X local del attachment propio termina hacia arriba en Y.
        point = rig.apply(matrix, [0, 0, 0])
        self.assertAlmostEqual(point[0], 0.0, places=6)
        self.assertAlmostEqual(point[1], 0.6, places=6)
        self.assertAlmostEqual(point[2], -0.1, places=6)

    def test_cotas_de_attachment_mantienen_funda_en_pelvis_y_arma_detras(self):
        hip = Builder._attachment_pair({"offset": [0.09, 0.5, -0.08], "rotate": [0, 0, 0], "scale": 1})
        back = Builder._attachment_pair({"offset": [-0.03, 0.9, -0.16], "rotate": [0, 0, 0], "scale": 1})
        hip_points = [rig.apply(hip, p) for p in ([0, -0.05, 0], [0, 0.05, 0])]
        back_points = [rig.apply(back, p) for p in ([0, -0.25, 0], [0, 0.25, 0])]
        self.assertGreaterEqual(min(p[1] for p in hip_points), 0.45)
        self.assertLessEqual(max(p[1] for p in hip_points), 0.55)
        self.assertLess(max(p[2] for p in back_points), 0.0)
        self.assertLessEqual(max(p[1] for p in back_points), 1.2)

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

from pathlib import Path
import ast
import hashlib
import string
import unittest
from PIL import Image
from ipurr.i18n import TEXT, tr
from ipurr.humor import IDLE, REACTIONS

ROOT = Path(__file__).resolve().parents[1]


class AssetTests(unittest.TestCase):
    def test_typing_frames_registered_and_distinct(self):
        hashes = set()
        for index in range(4):
            with Image.open(ROOT / "assets" / f"type{index}.png") as image:
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.size, (280, 240))
                self.assertEqual(image.getchannel("A").getextrema(), (0, 255))
                hashes.add(hashlib.sha256(image.tobytes()).digest())
        self.assertEqual(len(hashes), 4)

    def test_humor_poses(self):
        hashes = set()
        for name in ("coffee", "sleep", "glare", "frustrated"):
            with Image.open(ROOT / "assets" / f"{name}.png") as image:
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.size, (280, 240))
                self.assertEqual(image.getchannel("A").getextrema(), (0, 255))
                hashes.add(hashlib.sha256(image.tobytes()).digest())
        self.assertEqual(len(hashes), 4)
        for line in (*IDLE, *(line for lines in REACTIONS.values() for line in lines)):
            self.assertTrue((ROOT / "assets" / f"{line.art}.png").is_file())

    def test_icons(self):
        with Image.open(ROOT / "assets" / "IPurr.ico") as image:
            self.assertTrue({(16, 16), (32, 32), (48, 48), (256, 256)} <= image.ico.sizes())

    def test_all_assets(self):
        for name in ("saved", "trash", "move", "error", "search", "open", "icon", "idle"):
            with self.subTest(name=name), Image.open(ROOT / "assets" / f"{name}.png") as image:
                self.assertEqual(image.mode, "RGBA")
                image.verify()

    def test_translation_placeholders(self):
        fmt = string.Formatter()
        for key, (es, en) in TEXT.items():
            with self.subTest(key=key):
                a = {field for _, field, _, _ in fmt.parse(es) if field is not None}
                b = {field for _, field, _, _ in fmt.parse(en) if field is not None}
                self.assertEqual(a, b)
                self.assertTrue(es and en)
                self.assertTrue(tr("en", key, **{field: 1 for field in b}))
                self.assertTrue(tr("es", key, **{field: 1 for field in a}))

    def test_literal_ui_translation_keys(self):
        source = ast.parse((ROOT / "ipurr" / "ui.py").read_text(encoding="utf-8"))
        for node in ast.walk(source):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "t" and node.args:
                if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    self.assertIn(node.args[0].value, TEXT)

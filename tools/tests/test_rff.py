import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rff, palette

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
INST = os.path.join(ROOT, "out", "install")


class TestRff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = rff.Rff(os.path.join(INST, "BLOOD.RFF"))

    def test_header(self):
        self.assertEqual(self.r.version, 0x0300)
        self.assertEqual(self.r.count, 577)
        self.assertTrue(self.r.dir_ends_at_eof)

    def test_other_archives(self):
        self.assertEqual(rff.Rff(os.path.join(INST, "GUI.RFF")).count, 6)
        self.assertEqual(rff.Rff(os.path.join(INST, "SOUNDS.RFF")).count, 1657)

    def test_map_magic(self):
        e = next(x for x in self.r.entries if x.filename == "E1M1.MAP")
        self.assertEqual(self.r.read(e)[:6], b"BLM\x1a\x00\x07")

    def test_pal(self):
        e = next(x for x in self.r.entries if x.filename == "BLOOD.PAL")
        d = self.r.read(e)
        self.assertEqual(len(d), 768)
        self.assertEqual([tuple(d[i*3:i*3+3]) for i in range(4)], [(0,0,0),(11,11,11),(19,19,19),(27,27,27)])
        self.assertEqual(tuple(d[765:768]), (191, 0, 163))

    def test_pal_file(self):
        pal, _ = palette.load_pal(os.path.join(ROOT, "out", "rff", "BLOOD", "BLOOD.PAL"))
        self.assertEqual(pal[255], (191, 0, 163))


if __name__ == "__main__":
    unittest.main()

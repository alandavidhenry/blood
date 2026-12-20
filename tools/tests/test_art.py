import json, os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from PIL import Image
import art

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
INST = os.path.join(ROOT, "out", "install")
OUT = os.path.join(ROOT, "out")


class TestArt(unittest.TestCase):
    def test_size_identity_all(self):
        for i in range(16):
            a = art.ArtFile(os.path.join(INST, "TILES%03d.ART" % i))
            self.assertEqual((a.start, a.end), (i * 256, i * 256 + 255))
            self.assertTrue(a.size_ok)

    def test_round_trip(self):
        a = art.ArtFile(os.path.join(INST, "TILES000.ART"))
        ids = random.Random(1).sample([i for i in range(256) if a.w[i] > 0], 5)
        for i in ids:
            im = Image.open(os.path.join(OUT, "tiles", "%05d.png" % i))
            self.assertEqual(im.mode, "P")
            self.assertTrue(np.array_equal(np.array(im), a.tile(i)))

    def test_manifest_complete(self):
        m = json.load(open(os.path.join(OUT, "manifest.json")))
        self.assertEqual(sorted(map(int, m["tiles"])), list(range(4096)))
        self.assertEqual(m["tile_count"], 4096)
        for k, t in m["tiles"].items():
            if t["width"] > 0 and t["height"] > 0:
                with Image.open(os.path.join(OUT, t["png"])) as im:
                    self.assertEqual(im.size, (t["width"], t["height"]))
            else:
                self.assertIsNone(t["png"])


if __name__ == "__main__":
    unittest.main()

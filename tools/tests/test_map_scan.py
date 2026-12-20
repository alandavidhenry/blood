import json, os, sys, unittest, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import blood_map
import map_tiles_scan as scan

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "out")
MAP = os.path.join(OUT, "rff", "BLOOD", "E1M1.MAP")
MAN = os.path.join(OUT, "manifest.json")


class TestMapScan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = blood_map.load(MAP)
        cls.man = json.load(open(MAN))
        cls.checks = scan.run_checks(cls.m)
        cls.roles = scan.used_tiles(cls.m)

    def test_header(self):
        h = self.m.header
        exp = dict(x=7658, y=38271, z=0, ang=577, sect=22, pskybits=4, visibility=800, songid=0,
                   parallax=2, revision=4596, numsectors=155, numwalls=1498, numsprites=559)
        self.assertEqual(h, exp)
        self.assertEqual(self.m.version, 0x0700)

    def test_header2_sizes(self):
        self.assertEqual(self.m.ext_size, {"sprite": 56, "wall": 24, "sector": 60})
        self.assertEqual(self.m.sky_offsets, list(range(16)))

    def test_crc(self):
        d = open(MAP, "rb").read()
        self.assertEqual(self.m.stored_crc, zlib.crc32(d[:-4]) & 0xFFFFFFFF)
        self.assertEqual(self.m.stored_crc, self.m.computed_crc)

    def test_counts(self):
        self.assertEqual((len(self.m.sectors), len(self.m.walls), len(self.m.sprites)), (155, 1498, 559))

    def _ok(self, key):
        self.assertTrue(self.checks[key]["ok"], self.checks[key])

    def test_check1(self): self._ok("1_consumed_exactly_to_crc")
    def test_check2(self): self._ok("2_wallptr_running_sum")
    def test_check3(self): self._ok("3_point2_in_sector_and_loops_close")
    def test_check4(self): self._ok("4_nextwall_symmetry")
    def test_check5(self): self._ok("5_start_in_sector")
    def test_check6(self): self._ok("6_sprite_sectnum_in_range")
    def test_check7(self): self._ok("7_picnums_0_4095")

    def test_check5_negative(self):
        s = self.m.sectors[22]
        self.assertFalse(scan.point_in_sector(self.m, s, 10 ** 7, 10 ** 7))

    def test_ext_records_sized(self):
        for kind, lst in (("sector", self.m.sectors), ("wall", self.m.walls), ("sprite", self.m.sprites)):
            for r in lst:
                if r.extra > 0:
                    self.assertEqual(len(r.ext), self.m.ext_size[kind])
                else:
                    self.assertIsNone(r.ext)

    def test_used_set(self):
        direct = scan.direct_set(self.roles)
        self.assertTrue(direct)
        for t in direct:
            self.assertIn(str(t), self.man["tiles"])


if __name__ == "__main__":
    unittest.main()

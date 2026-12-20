import json, os, struct, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
import blood_map
import export_map_json
import validate_map
import render_map
import map_analysis as ma

MAP = os.path.join(ROOT, "out", "rff", "BLOOD", "E1M1.MAP")


class TestMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = blood_map.load(MAP)
        cls.checks = validate_map.validate(cls.m)
        cls.js = export_map_json.build(cls.m, "E1M1.MAP")

    def test_ext_counts(self):
        self.assertEqual(self.m.ext_counts, {"sector": 101, "wall": 49, "sprite": 451})
        for kind, L in (("sector", self.m.sectors), ("wall", self.m.walls), ("sprite", self.m.sprites)):
            self.assertEqual(sum(1 for r in L if r.xd is not None), self.m.ext_counts[kind])
            self.assertEqual(sum(1 for r in L if r.extra > 0), self.m.ext_counts[kind])

    def test_back_references(self):
        for L in (self.m.sectors, self.m.walls, self.m.sprites):
            for r in L:
                if r.xd is not None:
                    self.assertEqual(r.xd["reference"], r.index)

    def test_width_sums(self):
        self.assertEqual(blood_map.field_bits("sector"), 480)
        self.assertEqual(blood_map.field_bits("wall"), 192)
        self.assertEqual(blood_map.field_bits("sprite"), 448)
        for k, sz in self.m.ext_size.items():
            self.assertEqual(blood_map.field_bits(k), 8 * sz)

    def test_decode_bitorder(self):
        raw = bytes([0b00000101, 0xFF]) + bytes(22)
        # first field of xwall is reference s14: bits 0..13 = 0x0105 -> 0x05 | (0xFF&0x3f)<<8
        self.assertEqual(blood_map.decode_ext("wall", raw)["reference"], 0x3F05 - 0x4000)
        with self.assertRaises(blood_map.MapError):
            blood_map.decode_ext("wall", bytes(23))

    def test_json_roundtrip(self):
        s = json.loads(json.dumps(self.js))
        self.assertEqual(s["header"]["numsectors"], 155)
        self.assertEqual(s["header"]["numwalls"], 1498)
        self.assertEqual(s["header"]["numsprites"], 559)
        self.assertEqual(s["header2"]["ext_record_sizes"], {"sprite": 56, "wall": 24, "sector": 60})
        self.assertEqual(s["start"], {"x": -14976, "y": 33280, "z": -20480, "ang": 0, "sector": 30,
                                      "sprite": 48, "source": "type 1 sprite, data1 0"})
        self.assertEqual(s["editor_camera"], {"x": 7658, "y": 38271, "z": 0, "ang": 577, "sector": 22})
        self.assertEqual({k: s["header"][k] for k in ("x", "y", "z", "ang", "sect")},
                         {"x": 7658, "y": 38271, "z": 0, "ang": 577, "sect": 22})
        sec = s["sectors"][22]
        self.assertEqual((sec["wallptr"], sec["wallnum"], sec["area"]), (178, 4, 262144.0))
        self.assertEqual(sec["bbox"][2] - sec["bbox"][0], 1024)
        self.assertEqual(sec["bbox"][3] - sec["bbox"][1], 256)
        self.assertEqual(ma.point_in_poly(ma.loop_points(self.m, sec["loops"][0]), 7658, 38271), 1)
        self.assertEqual(s["walls"][178]["sector"], 22)
        self.assertEqual(s["sectors"][6]["blood"]["type"], 600)
        self.assertEqual(len(s["notes"]) > 0, True)

    def test_phase1_checks(self):
        for k in list(self.checks)[:7]:
            self.assertTrue(self.checks[k]["ok"], k)

    def test_checks_8_to_12(self):
        c = self.checks
        self.assertTrue(c["8_extended_back_references"]["ok"])
        self.assertTrue(c["9_loop_orientation"]["ok"])
        self.assertEqual(c["9_loop_orientation"]["outer_loop_winding_on_screen"], {"cw": 153, "degenerate": 2})
        self.assertEqual(c["9_loop_orientation"]["inner_loop_winding_on_screen"], {"ccw": 19})
        self.assertEqual(c["9_loop_orientation"]["degenerate_zero_area_loops_in_sectors"], [35, 37])
        self.assertTrue(c["10_floorz_ge_ceilingz"]["ok"])
        self.assertEqual(c["10_floorz_ge_ceilingz"]["equal_floor_ceiling_count"], 12)
        # known exception: exactly one crossing, sector 55 walls 408/410
        x = c["11_no_wall_crossings_in_sector"]
        self.assertFalse(x["ok"])
        self.assertEqual([(e["sector"], e["walls"]) for e in x["proper_crossings"]], [(55, [408, 410])])
        self.assertTrue(c["12_portal_reverse_endpoints"]["ok"])
        self.assertEqual(c["12_portal_reverse_endpoints"]["portal_walls"], 756)

    def test_render(self):
        with tempfile.TemporaryDirectory() as d:
            r = render_map.render(MAP, d)
            from PIL import Image
            with Image.open(r["png"]) as im:
                self.assertEqual(max(im.size), 4096)
                self.assertEqual(im.size, tuple(r["full_size"]))
            self.assertTrue(os.path.getsize(r["svg"]) > 100000)
            svg = open(r["svg"], encoding="utf-8").read()
            self.assertEqual(svg.count("data-sector="), 155 + 153)  # 153 labels: zero-area sectors 35, 37 have none
            self.assertEqual(svg.count("<path "), 155)
            with Image.open(r["crop"]) as c:
                self.assertEqual(c.size, tuple(r["crop_size"]))
            self.assertAlmostEqual(r["crop_size"][0] / 4096 * 1.0, 750 / 4096, places=2)


if __name__ == "__main__":
    unittest.main()

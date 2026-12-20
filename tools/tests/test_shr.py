import os, sys, tempfile, unittest, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shr, blast

CD = r"C:\BloodCD"


class TestShr(unittest.TestCase):
    def test_reg5_header_and_count(self):
        buf, ents = shr.read_entries(os.path.join(CD, "REG5.SHR"))
        self.assertEqual(buf[:14], bytes(14))
        self.assertEqual(struct.unpack_from("<HHH", buf, 0x0E), (0x74, 24, 0x74))
        self.assertEqual(len(ents), 24)
        self.assertEqual(ents[0].name, "COMMIT.DAT")
        self.assertTrue(all(e.attrs == 0x20 for e in ents))
        last = ents[-1]
        self.assertEqual(last.data_off + last.stored, len(buf))

    def test_reg5_all_entries_exact_consumption(self):
        buf, ents = shr.read_entries(os.path.join(CD, "REG5.SHR"))
        for e in ents:
            data, consumed, lit, bits = shr.decompress(buf, e)
            self.assertEqual(consumed, e.stored, e.name)
            self.assertIn(lit, (0, 1))
            self.assertIn(bits, (4, 5, 6))
        txt = shr.decompress(buf, ents[0])[0]
        self.assertTrue(txt.startswith(b"[Commit]"))

    def test_reg2_blood_rff_signature(self):
        buf, ents = shr.read_entries(os.path.join(CD, "REG2.SHR"))
        self.assertEqual(ents[0].name, "BLOOD.RFF")
        data = shr.decompress(buf, ents[0])[0]
        self.assertEqual(data[:4], b"RFF\x1a")

    def test_unsafe_paths_rejected(self):
        for bad in (r"..\x", r"C:\x", r"\x", "a/../b", "/x", ""):
            with self.assertRaises(shr.UnsafePath, msg=bad):
                shr.safe_relpath(bad)
        self.assertEqual(shr.safe_relpath(r"TEN\DATA.1"), ["TEN", "DATA.1"])

    def test_bad_stream_raises(self):
        with self.assertRaises(blast.BlastError):
            blast.explode(b"\x07\x06\x00\x00")
        with self.assertRaises(blast.BlastError):
            blast.explode(b"\x00\x06\xff")  # truncated

    def test_collision_reported(self):
        with tempfile.TemporaryDirectory() as d:
            written, recs = set(), []
            shr.unpack(os.path.join(CD, "REG2.SHR"), d, written, recs, log=lambda *_: None)
            n, t, probs = shr.unpack(os.path.join(CD, "REG2.SHR"), d, written, [], log=lambda *_: None)
            self.assertEqual(len(probs), 1)
            self.assertIn("collision", probs[0])


if __name__ == "__main__":
    unittest.main()

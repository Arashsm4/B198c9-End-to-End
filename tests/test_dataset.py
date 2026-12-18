"""Run with python -m unittest discover -s tests, or pytest."""
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from scripts.validate import CHANNELS, DEFAULT, scan

# Small synthetic matrices test the scanner without reading 96 million values every time.
class DatasetTests(TestCase):
    def test_schedule(self):
        self.assertEqual(len(CHANNELS), 17)
        self.assertEqual(sum(d[2] * 60 for d in CHANNELS.values()), 43680)
        self.assertEqual(sum(CHANNELS[s][2] * 60 for s in DEFAULT), 12720)
    # Statistics and digests: the arithmetic also needs an inspection.
    def test_variance_and_checksum(self):
        raw = b"\t".join([b"1"] * 60) + b"\r\n" + b"\t".join([b"3"] * 60)
        r = scan(BytesIO(raw), "VS1", 2)
        self.assertTrue(r["valid"])
        self.assertEqual(r["sha256"], sha256(raw).hexdigest())
        self.assertEqual((r["observations"], r["mean"], r["sd"]), (120, 2, 1))
    # Bad values and row widths get their own counters. No sweeping under the rug.
    def test_bad_values_and_width(self):
        raw = b"\t".join([b"", b"bad", b"nan", b"inf"] + [b"0"] * 55)
        r = scan(BytesIO(raw), "TS1", 1)
        self.assertFalse(r["valid"])
        self.assertEqual(r["errors"], dict(missing=2, non_numeric=1,
            non_finite=2, wrong_width=1, extra_fields=0, bad_labels=0))
    # Profile labels have finite allowed domains; imagination does not count.
    def test_categorical_domains(self):
        self.assertTrue(scan(BytesIO(b"3\t73\t2\t90\t1\n"), "profile", 1)["valid"])
        self.assertFalse(scan(BytesIO(b"3\t73\t2\t90\t2\n"), "profile", 1)["valid"])
    # A missing cycle should not quietly become a shorter successful dataset.
    def test_missing_cycle(self):
        r = scan(BytesIO(b"\t".join([b"3"] * 60)), "TS1", 2)
        self.assertFalse(r["valid"])

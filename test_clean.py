import json
import unittest
from fractions import Fraction

import numpy as np

import clean


class Rules(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads(clean.DEFAULT.read_text())
        self.rate = Fraction(30, 1)

    def test_short_false_positive(self):
        tags = [-1] * 10 + [0, 0] + [-1] * 10
        self.assertEqual(clean.plan(tags, self.cfg, self.rate), ([-1] * 22, 22))

    def test_only_end_card_at_end(self):
        tags = [0] * 5 + [-2] * 100 + [1] * 25 + [-2] * 120
        labels, end = clean.plan(tags, self.cfg, self.rate)
        self.assertEqual(end, 130)
        self.assertEqual(labels[5:105], [-1] * 100)
        self.assertEqual(labels[:5], [0] * 5)

    def test_no_cut_ambiguous(self):
        for length in (4, 181):
            tags = [0] * 15 + [-2] * length
            self.assertEqual(clean.plan(tags, self.cfg, self.rate)[1], len(tags))

    def test_fixed_timing(self):
        tags, end = clean.fixed_segments([5, 48.733333], 1582, self.rate)
        self.assertEqual(end, 1462)
        self.assertEqual(tags, [0] * 150 + [1] * 1312 + [-2] * 120)
        with self.assertRaises(ValueError):
            clean.fixed_segments([100, 60], 1582, self.rate)

    def test_no_logo(self):
        w, h = self.cfg["size"]
        a = bytes([38]) * (w * h) + bytes([128]) * (w * h // 2)
        self.assertEqual(clean.classify(a, self.cfg), -1)
        # Opposite colours in unrelated positions should not trigger a match.
        u = np.full((h // 2, w // 2), 128, np.uint8)
        v = u.copy()
        u[235:240, 9:13] = 240
        v[248:255, 27:31] = 240
        self.assertFalse(clean.note_matches(u, v, 39, 497))

    def test_colourful_background(self):
        # Blocks of colour can match all four edge tests without a logo.
        u = np.full((512, 288), 128, np.uint8)
        v = u.copy()
        u[229:257, 9:24] = 200
        v[229:257, 24:34] = 200
        self.assertFalse(clean.note_matches(u, v, 39, 497))

    def test_region_bounds(self):
        for rect in ((-1, 0, 1, 1), (0, 0, 201, 2), (0, 0, 0, 12), (0, 0, 200, 100)):
            with self.assertRaises(ValueError):
                clean.region_mask(rect, (200, 100))

    def test_demo_region(self):
        size = (1152, 720)
        mask = clean.region_mask((272, 116, 214, 44), size)
        self.assertEqual(np.count_nonzero(mask), 214 * 44)
        frame = np.full(1152 * 720 * 3 // 2, 128, dtype=np.uint8)
        y, _, _ = clean.planes(frame, size)
        y[127:145, 289:465] = 235
        result = clean.repair(frame.tobytes(), size, clean.prepare(mask))
        filled, _, _ = clean.planes(result, size)
        self.assertLess(int(filled[130, 320]), 140)
        self.assertTrue(np.array_equal(filled[180:, :], y[180:, :]))

    def test_outside_roi_unchanged(self):
        w, h = self.cfg["size"]
        data = (
            np.random.default_rng(22)
            .integers(16, 230, w * h * 3 // 2, dtype=np.uint8)
            .tobytes()
        )
        m = clean.mask_for(self.cfg["marks"][1], (w, h))
        repaired = clean.repair(
            data, (w, h), clean.prepare(m, self.cfg["marks"][1]["protect_top"])
        )
        self.assertEqual(len(data), len(repaired))
        self.assertNotEqual(data, repaired)
        for i, (before, after) in enumerate(
            zip(clean.planes(data, (w, h)), clean.planes(repaired, (w, h)))
        ):
            self.assertTrue(
                np.array_equal(
                    before[: 770 // (2 if i else 1)], after[: 770 // (2 if i else 1)]
                )
            )


if __name__ == "__main__":
    unittest.main()

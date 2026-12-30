import csv
import json
from pathlib import Path
import unittest

from PIL import Image

import castles as c


class CastleTests(unittest.TestCase):
    def test_noise(self):
        noise = c.tape(8)
        self.assertEqual(len(noise), 12296)
        self.assertEqual(noise[:16], "ILXKKTURD6HLI73G")
        self.assertTrue(set(noise) <= set(c.ABC))

    def test_selectors(self):
        train = {c.selector(s) for s in c.SEEDS}
        test = {c.selector(s + 1024) for s in c.SEEDS}
        self.assertEqual(len(train), 64)
        self.assertEqual(train, test)

    def test_grid_and_delta(self):
        im = Image.new("RGB", (192, 128), "black")
        white = Image.new("RGB", im.size, "white")
        self.assertEqual(c.distance(c.grid(im), c.grid(white)), 0)
        im.putpixel((0, 0), (255, 0, 0))
        self.assertEqual(c.delta(im, Image.new("RGB", im.size))[0], 1)

    def test_connected_components(self):
        self.assertEqual(c.groups([[0], [8], [4], [13]]), [[0, 1, 2], [3]])

    @unittest.skipUnless(c.PATH.exists(), "Run fetch.py for the font integration check")
    def test_official_input(self):
        first = (c.PATH.parent / "inputs/p0.txt").read_text().strip()
        self.assertEqual(first, "a closeup of a red panda|" + c.tape(0) + ".")

    @unittest.skipUnless(Path("out/summary.json").exists(), "Run castles.py for the full comparison")
    def test_reproduction(self):
        ref = json.loads(Path("results/summary.json").read_text())
        run = json.loads(Path("out/summary.json").read_text())
        for case in ("bare", "snow"):
            for key in ("groups", "sizes", "unique_rgb", "held_out_matches", "held_out_exact"):
                self.assertEqual(ref[case][key], run[case][key], (case, key))
        def counts(path):
            with open(path) as file:
                return {r["test"]: int(r["changed_pixels"]) for r in csv.DictReader(file)}
        self.assertEqual(counts("results/probes.csv"), counts("out/probes.csv"))


if __name__ == "__main__":
    unittest.main()

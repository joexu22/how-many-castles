"""Render Neuron Harbor 85 and compare text shaping with a JPEG lookup table."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path
from statistics import mean
import subprocess

from PIL import Image, ImageChops, ImageStat, __version__ as pillow_version
from fetch import PATH, FONT, check

ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
SNOW = "a castle in snow"
SEEDS = list(range(32)) + list(range(64, 96))
THRESHOLD = 5.0
OUT = Path("out")


def tape(seed):
    """Reproduce the official editor's unsigned xorshift32 noise sequence."""
    x = seed ^ 0xA5366B4D
    symbols = []
    for i in range(12296 + 4):
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        if i >= 4:
            symbols.append(ABC[seed & 31 if i == 4 else x >> 27])
    return "".join(symbols)


def render(font, prompt, noise, step=16):
    line = f"{prompt}|{noise}."
    cmd = ["hb-view", "--shapers=ot", "--margin=0", "--font-size=128",
           f"--variations=PLAY={step}", "-O", "png", str(font)]
    raw = subprocess.run(cmd, input=line.encode("ascii"), stdout=subprocess.PIPE,
                         check=True, timeout=30).stdout
    with Image.open(io.BytesIO(raw)) as frame:
        if frame.size != (192, 128):
            raise ValueError(f"Unexpected image size {frame.size}. Check HarfBuzz and the font.")
        return frame.convert("RGB")


def grid(image):
    """Mean-centered luminance in 12 x 8 disjoint blocks. No intermediate rounding."""
    pixels = image.load()
    values = []
    for y in range(0, 128, 16):
        for x in range(0, 192, 16):
            total = 0
            for j in range(y, y + 16):
                for i in range(x, x + 16):
                    r, g, b = pixels[i, j]
                    total += 299*r + 587*g + 114*b
            values.append(total / 256000)
    center = mean(values)
    return [v - center for v in values]


def distance(a, b):
    return math.dist(a, b) / math.sqrt(len(a))


def groups(grids):
    """Connected components under the threshold, with deterministic labels."""
    labels = list(range(len(grids)))
    for i, j in combinations(range(len(grids)), 2):
        if distance(grids[i], grids[j]) < THRESHOLD:
            keep, drop = sorted((labels[i], labels[j]))
            labels = [keep if k == drop else k for k in labels]
    return [[i for i, k in enumerate(labels) if k == label] for label in sorted(set(labels))]


def delta(a, b):
    diff = ImageChops.difference(a, b)
    r, g, b = diff.split()
    same = ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()[0]
    return 192*128 - same, mean(ImageStat.Stat(diff).mean)


def jpg(image):
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=90, subsampling=2, optimize=True)
    return buf.getvalue()


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def selector(seed):
    noise = tape(seed)
    return noise[0], ABC.index(noise[3]) >> 4


def analyze(name, prompt, images):
    folder = OUT / name
    folder.mkdir(exist_ok=True)
    grids = list(map(grid, images))
    clusters = groups(grids)
    encodings = list(map(jpg, images))
    lookups, errors, raw_errors, rows = {}, [], [], []
    payload = 0
    # Give lookup every advantage: derive the mapping from the same 64 renders.
    for label, members in enumerate(clusters):
        rep = min(members, key=lambda i: sum(distance(grids[i], grids[j]) for j in members))
        data = encodings[rep]
        payload += len(data)
        (folder / f"view-{label:02}.jpg").write_bytes(data)
        lookup = Image.open(io.BytesIO(data)).convert("RGB")
        for i in members:
            image = images[i]
            image.save(folder / f"seed-{SEEDS[i]:02}.png")
            lookups[i] = label
            changed, mae = delta(image, lookup)
            errors.append(mae)
            raw_errors.append(delta(image, images[rep])[1])
            rows.append(dict(prompt=prompt, seed=SEEDS[i], group=label, representative=SEEDS[rep],
                             rgb_sha256=hashlib.sha256(image.tobytes()).hexdigest(),
                             jpeg_bytes=len(encodings[i]), lookup_changed=changed,
                             lookup_mae=round(mae, 5)))
    # The index is a byte per seed, in SEEDS order. Codec and prompt dispatch excluded.
    (folder / "index.bin").write_bytes(bytes(lookups[i] for i in range(len(SEEDS))))
    write_csv(OUT / f"{name}.csv", sorted(rows, key=lambda r: r["seed"]))
    within, between = [], []
    for i, j in combinations(range(len(images)), 2):
        target = within if lookups[i] == lookups[j] else between
        target.append(distance(grids[i], grids[j]))
    values = dict(prompt=prompt, unique_rgb=len({r["rgb_sha256"] for r in rows}),
                  groups=len(clusters), sizes=sorted(map(len, clusters)),
                  max_within=round(max(within, default=0), 5),
                  min_between=round(min(between), 5) if between else None,
                  all_jpeg_bytes=sum(map(len, encodings)),
                  lookup_bytes=len(SEEDS) + payload,
                  representative_mae=round(mean(raw_errors), 5), lookup_mae=round(mean(errors), 5))
    return values


def load_lookup(name):
    """Load a prompt-specific JPEG library. This path needs no font or HarfBuzz."""
    folder = OUT / name
    index = (folder / "index.bin").read_bytes()
    table = dict(zip(map(selector, SEEDS), index))
    if len(table) != 64:
        raise ValueError("Missing selector combinations")
    views = {}
    for label in set(index):
        with Image.open(folder / f"view-{label:02}.jpg") as image:
            views[label] = image.convert("RGB")
    def predict(seed):
        return views[table[selector(seed)]]

    return predict


def holdout(font, name, prompt, workers):
    """Reuse only the exported index and JPEGs on previously unseen noise tails."""
    lookup = load_lookup(name)

    def evaluate(seed):
        # Choose the JPEG before asking HarfBuzz for ground truth.
        prediction = lookup(seed)
        actual = render(font, prompt, tape(seed))
        changed, mae = delta(actual, prediction)
        d = distance(grid(actual), grid(prediction))
        return dict(seed=seed, changed_pixels=changed, mae=round(mae, 5),
                    coarse_rms=round(d, 5), matched=int(d < THRESHOLD))

    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(evaluate, [n + 1024 for n in SEEDS]))
    write_csv(OUT / f"{name}-holdout.csv", rows)
    return dict(held_out_matches=sum(r["matched"] for r in rows),
                held_out_mae=round(mean(r["mae"] for r in rows), 5),
                held_out_exact=sum(r["changed_pixels"] == 0 for r in rows))


def probe(font, ref):
    noise = tape(8)
    tests = []
    for pos in [4, 9, 10, 6122, 6217, 6218, 9001, 12296]:
        i = pos - 1
        replacement = ABC[ABC.index(noise[i]) ^ 31]
        altered = noise[:i] + replacement + noise[i+1:]
        tests.append((f"symbol-{pos}", SNOW, altered))
    tests += [("new-tail", SNOW, noise[:8] + tape(77)[8:]),
              ("extra-words", SNOW + " with a robot", noise)]
    rows = []
    for label, prompt, altered in tests:
        image = render(font, prompt, altered)
        image.save(OUT / f"{label}.png")
        changed, mae = delta(ref, image)
        rows.append(dict(test=label, changed_pixels=changed, mae=round(mae, 5)))
    write_csv(OUT / "probes.csv", rows)


def run(font, workers):
    OUT.mkdir(exist_ok=True)
    version = subprocess.check_output(["hb-view", "--version"], text=True).splitlines()[0]
    report = dict(font_sha256=FONT, harfbuzz=version, pillow=pillow_version, threshold=THRESHOLD)
    for name, prompt in [("snow", SNOW), ("bare", "a castle")]:
        with ThreadPoolExecutor(workers) as pool:
            images = list(pool.map(lambda seed: render(font, prompt, tape(seed)), SEEDS))
        report[name] = analyze(name, prompt, images)
        report[name].update(holdout(font, name, prompt, workers))
        if name == "snow":
            probe(font, images[SEEDS.index(8)])
    text = json.dumps(report, indent=2) + "\n"
    (OUT / "summary.json").write_text(text)
    print(text)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font", type=Path, default=PATH)
    p.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--lookup", choices=("snow", "bare"), help="Use an existing JPEG library")
    mode.add_argument("--one", metavar="PROMPT", help="Render just one lowercase prompt")
    p.add_argument("--seed", type=int, default=8)
    p.add_argument("--step", type=int, choices=range(17), default=16)
    args = p.parse_args()
    if args.lookup:
        load_lookup(args.lookup)(args.seed).save(OUT / "lookup.png")
        print("Saved out/lookup.png")
        raise SystemExit(0)
    check(args.font.read_bytes(), FONT)
    if args.one:
        OUT.mkdir(exist_ok=True)
        render(args.font, args.one, tape(args.seed), args.step).save(OUT / "one.png")
        print("Saved out/one.png")
    else:
        run(args.font, args.workers)

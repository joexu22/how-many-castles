![How many castles? 64 seeds gave 32 layout groups for “a castle” and two for “a castle in snow”.](results/castles.svg)

My first question about [Max Bridgland’s Neuron.ttf](https://github.com/M4cs/Neuron.ttf) was simple. **If I had 42.6 MB to spend on a folder of pictures and a table mapping words to files, how close could I get?**

I started with a snowy castle. Changing the seed gave me a different image every time. After a few tries the towers started looking familiar. So I counted two things separately. How often do the pixels change? How often does the *castle* change?

[Run the experiment](#run-the-experiment) · [Inspect the measurements](results/summary.json) · [Read the method](METHOD.md) · [Try the original](https://glyphs.maxbridgland.com/neuron/harbor/)

## Two JPEGs go a long way

For each prompt I rendered 64 images with the actual Harbor 85 font, grouped them by coarse layout, then saved one JPEG per group. I gave the lookup table another 64 seeds per prompt and compared its predictions against fresh font renders.

| Measurement | `a castle` | `a castle in snow` |
|---|---:|---:|
| Distinct RGB images in the first 64 | 64 | 64 |
| Layout groups | 32 | **2** |
| JPEGs plus a 64-byte index | 332,157 B | **19,430 B** |
| Fresh renders matching the predicted layout | 64 / 64 | 64 / 64 |
| Fresh renders matching every pixel | 0 / 64 | 0 / 64 |
| Mean absolute error per channel, out of 255 | 6.80 | 5.72 |

Adding “in snow” narrowed the range of layouts by a factor of 16. For this prompt, two pictures were enough to predict where the big shapes would land. Look closely at the snow on a roof and the lookup starts losing information.

**The 19 KB figure covers one fixed prompt.** The 42.6 MB font handles 85 subjects, cues, intermediate steps and local variations. The lookup gets the font's own output as source material and uses its documented view selector. Fresh seeds exercise new noise within those same choices. A full vocabulary comparison is still open.

## What happens if I change one character?

Harbor reads a lowercase phrase, a vertical bar, 12,296 noise characters and a period as one line of text. I kept the seed-8 castle and edited the noise directly. Counts are out of 24,576 native pixels.

| Edit | Pixels changed |
|---|---:|
| Flip all five bits of noise symbol 4 | 24,340 |
| Flip all five bits of noise symbol 10 | 4 |
| Keep the first eight symbols and replace the rest | 15,769 |
| Add “with a robot” to the prompt | 0 |

The fourth symbol can move the whole castle. The tenth changed a single 2 × 2 patch in this trial. Replacing the tail changed most pixels while leaving the building in place. That's why counting unique images alone gives such a poor answer to the original question. [All ten probes](results/probes.csv)

## Run the experiment

Use Python 3.10 or newer, curl and a recent HarfBuzz build with `hb-view` and PNG support. The reference run used Apple silicon, HarfBuzz 15.1.0 and Pillow 12.3.0. On macOS, install HarfBuzz with `brew install harfbuzz`. On Debian or Ubuntu the utilities are in `libharfbuzz-bin`.

~~~sh
git clone https://github.com/joexu22/how-many-castles.git
cd how-many-castles
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python fetch.py
python castles.py
python -m unittest -v
~~~

The fetcher downloads the [official kit](https://glyphs.maxbridgland.com/neuron/harbor/Neuron-Harbor.zip), verifies the archive and TTF against pinned SHA-256 values, and keeps the kit in `kit/`. If you already have that release, put its extracted contents there. The experiment runs locally without installing the font. It writes images, JPEG libraries and measurements to `out/`. Reference measurements stay in [results/](results/).

### Compare a fresh seed

After the full run, make the prediction first. The first command only needs the local JPEG library and Python dependencies. The second invokes HarfBuzz.

~~~sh
python castles.py --lookup snow --seed 1032
python castles.py --one 'a castle in snow' --seed 1032
~~~

Open `out/lookup.png` and `out/one.png` side by side. Try `--lookup bare` with `--one 'a castle'` next. Use `--step 8` on the font command to inspect the halfway point.

### Just the font and a terminal

After downloading the kit, this one-liner renders a castle without the Python experiment or the author's editor. A constant string works as the noise input.

~~~sh
perl -e 'print "a castle in snow|", "A" x 12296, "."' |
  hb-view --shapers=ot --font-size=128 --margin=0 kit/Neuron-Harbor.ttf -o castle.png
~~~

## Where I'd take this next

1. **Spend the whole 42.6 MB.** Build a shared library across all 85 subjects. Charge the lookup for its prompt parser, aliases and index. Plot layout coverage and pixel error against bytes at several JPEG and WebP qualities.
2. **Ask people what changed.** Show unlabeled pairs and ask whether the building changed or just the texture. Compare those answers with the 12 × 8 brightness test. Color-only edits are a likely failure case.
3. **Give the lookup a patch dictionary.** Start with two snowy views and spend another 10 KB on reusable roof, tree and snow details. Measure how much local variation that buys.
4. **Make a tiny original font.** Start from a dozen drawings I have permission to use. Measure the cost of compiling them into OpenType rules separately from the cost of creating the art.

## Credit and scope

This is an independent reproduction of **rendering and diversity measurements**. Max Bridgland built Neuron.ttf and already documented the two-view snow example and the coarse brightness metric in the [Harbor 85 release notes](https://github.com/M4cs/Neuron.ttf/blob/research/latent/diffusion/varphoto/WIDE-TRAINING.md). This repo extends that observation to 64 selector combinations, adds controlled edits and implements a competing JPEG lookup.

The original font, editor, training material and rendered images stay outside this repository. Keep the upstream credits with the downloaded kit. The [research repository](https://github.com/M4cs/Neuron.ttf) describes the training process and which inputs remain private.

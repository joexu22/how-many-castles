# How the comparison works

## The execution environment

HarfBuzz applies an ordered sequence of OpenType rules to one unbroken string. A typical font might replace a pair of letters with a ligature. Here, sequences of glyph substitutions recognize the prompt, choose a spatial pattern and update small regions according to their neighbors. A color glyph decoder paints 6,144 patches of 2 × 2 pixels. The font's PLAY axis controls how many of the 16 sampling stages run.

The Python code generates noise and calls `hb-view`. The original editor, a GPU and the offline teacher model are unnecessary for that step. Building the model is a separate job. The author reports 36.86 seconds for a repeat CPU fit and 1.71 seconds for compilation **after** preparing the example bank and earlier components. Those figures exclude generating 10,592 teacher responses. See [Harbor 85 training notes](https://github.com/M4cs/Neuron.ttf/blob/research/latent/diffusion/varphoto/WIDE-TRAINING.md) and [the decoder description](https://github.com/M4cs/Neuron.ttf/tree/research/latent/diffusion/varphoto).

## Sampling

- Use the release identified by the TTF hash in [summary.json](results/summary.json). Render with the OpenType shaper, zero margins, 128 px font size and PLAY at 16, producing 192 × 128 RGB pixels. Hash the RGB bytes directly to ignore PNG metadata.
- Reproduce the editor's noise stream with unsigned 32-bit xorshift operations. Symbol one encodes the low five seed bits. The high bit of symbol four selects a view. The alphabet is A–Z followed by 2–7. See [the implementation](castles.py) and [the official editor](https://glyphs.maxbridgland.com/neuron/harbor/).
- The initial seeds are 0–31 and 64–95. This order covers all 32 × 2 selector combinations once. The second set adds 1,024 to each seed and covers those combinations again. These are deliberately chosen controls. They cannot establish performance on unseen prompts or unseen layouts.

## A deliberately rough definition of layout

Partition the image into a 12 × 8 grid of 16 × 16 pixel squares. Average 0.299R + 0.587G + 0.114B within each square and subtract the grid's overall mean. Compute the root mean square difference between two centered grids. Join pairs with distance strictly below 5 and take the connected components, separately for each prompt.

A chain of similar pairs could join dissimilar endpoints. Check the largest distance within any group and the smallest distance across groups in the initial sample.

| Prompt | Largest within | Smallest across |
|---|---:|---:|
| a castle | 0.923 | 29.128 |
| a castle in snow | 0.798 | 44.177 |

There is a wide gap for these two prompts. A threshold anywhere from 1 to 29 gives the same groups. Two pictures with different hues or very small objects could still collide. Layout agreement here means passing this particular coarse test.

## The competing lookup

Choose the member with the lowest sum of distances to the rest of its group, breaking ties in seed order. Save that image as an optimized Pillow JPEG at quality 90 with 4:2:0 chroma subsampling. Store a one-byte group number per initial seed. The lookup reconstructs the selector-to-index mapping from the public seed schedule. Each prompt has its own library.

The payload counts actual JPEG lengths plus 64 index bytes. It excludes code, filenames, filesystem overhead and the cost of dispatching language to the right library. The selected images and the mapping come from the initial sample. For each new seed, choose the JPEG before rendering the comparison image. A match uses the same distance threshold against the decoded JPEG. Mean absolute error averages the absolute differences across all RGB channels, pixels and seeds. A changed pixel has at least one changed channel.

JPEG compression itself introduces error. To isolate the loss from choosing one representative, the initial-sample report also includes error **before** JPEG compression. For snow that error was 4.36 channel levels, rising to 5.64 with JPEG. The single-symbol edits give separate evidence of local variation in the font itself.

## Reading the files

| Files | Contents |
|---|---|
| [bare.csv](results/bare.csv), [snow.csv](results/snow.csv) | Initial seeds, group IDs, representative seeds, RGB hashes, image sizes and in-sample lookup errors |
| [bare-holdout.csv](results/bare-holdout.csv), [snow-holdout.csv](results/snow-holdout.csv) | Per-seed layout distance, match flag, pixel count and error on fresh noise |
| [probes.csv](results/probes.csv) | Differences from seed 8. Symbol positions count from one after the bar. Single edits XOR the alphabet index with 31. The replacement tail comes from seed 77. |
| [summary.json](results/summary.json) | Versions, group sizes, distances, storage totals and accuracy |

The tests compare selector coverage, probe counts and group outcomes. HarfBuzz and JPEG codec versions can affect byte counts or color values. Keep your generated files under `out/` and compare them with the reference before drawing conclusions.

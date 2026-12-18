[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=robot-bread-20261218)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/Luis-00004/robot-bread-20261218/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=robot-bread-20261218)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/Luis-00004/robot-bread-20261218/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=robot-bread-20261218)

# Robot Bread

A tiny, earnest, flour-dusted kitchen robot proudly presents its sourdough
loaf — which has hilariously baked into the robot's own likeness: round
bulging dome, crust antenna nub, ear knobs, and scoring-slash eyes and smile.
Robot and loaf gaze at each other, delighted.

One 1024×1024 image, drawn entirely by code: a pure-Python-stdlib rasterizer
(scanline shapes and gradients, supersampled 2× and box-downsampled, PNG
written via `zlib`/`struct`). No third-party packages, no network, fully
deterministic — every run produces byte-identical output.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py entry.png  # optional: explicit output path
```

Entered on make.fun: https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef

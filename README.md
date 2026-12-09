# autostereogram-skill

English | [日本語 (README.ja.md)](README.ja.md)

Generate and independently verify single-image autostereograms (SIRDS / Magic Eye images) without lateral shift or double contours (ghosting), using standalone Python scripts (`numpy` + `Pillow` only) and an agent skill for **Antigravity**, **Claude Code**, and **Codex**.

Just pass this GitHub repository URL to your AI coding agent and ask it to follow the instructions to create a stereogram of any subject you want.

## Quick Start with AI Agents

### Pass the URL to Antigravity / Claude Code / Codex

Paste this prompt into your agent:

```text
Follow https://github.com/shoei05/autostereogram-skill to generate a parallel-view autostereogram of Mount Fuji, along with the answer artwork and an independently decoded depth map.
```

### Or Clone the Repository

This repository includes `.agents/skills/autostereogram/SKILL.md` and `AGENTS.md`. When you open the cloned folder in Antigravity, Claude Code, or Codex, the skill is discovered automatically.

```bash
git clone https://github.com/shoei05/autostereogram-skill.git
cd autostereogram-skill
```

## Six Design Rules for Shift-Free, Ghost-Free Autostereograms

Asking an image-generation model to draw an autostereogram directly breaks pixel-level repeat spacing, and naive left-to-right pixel copying shifts the perceived shape sideways and causes double edges on overlapping objects. Based on Thimbleby, Inglis & Witten (1994) and visual verification, six rules eliminate those artifacts:

| Rule | Common Pitfall | Verified Design |
| --- | --- | --- |
| 1. Split art & math | Asking an image AI to draw the stereogram directly | Use AI or vector shapes for clean artwork/silhouettes only; compute stereo shifts in Python |
| 2. Single depth map | Encoding overlapping objects separately and compositing | Merge all objects into one nearest-surface grayscale depth map (white = near, black = far) |
| 3. Centered links | One-sided left-to-right copy (`out[x] = out[x - P + d]`) | Symmetric placement around the artwork position (`left = x - s // 2`, `right = left + s`) |
| 4. Dual-eye occlusion | Keeping correspondences hidden from either eye | Apply hidden-surface removal so nearer surfaces win on both left- and right-eye pixels |
| 5. 4x width & fine grain | 1x resolution with recognizable motifs (e.g., flowers) | Compute at 4x horizontal supersampling and use fine random grain to prevent false eye locks |
| 6. Independent decode | Verifying only with the encoder's own logic | Decode the finished PNG with a separate midpoint-matching script and check shift numerically |

Default parameters: **parallel view, 90 px background period, 14 px max disparity, 4x horizontal supersampling, and two centered top guide dots spaced by `P`**.

## Demo 1: Mount Fuji, Rising Sun, and Clouds (3 Layers)

Generated with `scripts/generate_stereogram.py --preset fuji --palette indigo` and verified with `scripts/verify_stereogram.py`.

### Autostereogram (Parallel View)

Relax your gaze slightly behind the screen until the two dots at the top split into three and the middle dot overlaps, then glance down at the indigo grain pattern.

![Parallel-view autostereogram of Mount Fuji](examples/demo-fuji/fuji-stereo.png)

### Answer Artwork, Height Map, and Independent Verification

| Answer Artwork | Input Depth Map (White = Near) | Independently Decoded Map |
| --- | --- | --- |
| ![Mount Fuji answer artwork](examples/demo-fuji/fuji-art.png) | ![Mount Fuji depth map](examples/demo-fuji/fuji-depth.png) | ![Mount Fuji decoded depth map](examples/demo-fuji/fuji-decoded.png) |

Independent decoder (`scripts/verify_stereogram.py`) measurements:
- Known-shift control test (+12 px right-shifted rectangle): detected **`+12.0 px`** (correlation `0.9766`)
- Mount Fuji global alignment error: **`dx = 0.0 px`, `dy = 0.0 px`** (correlation `0.9881`)
- Foreground mean absolute error: **`0.31 px`** (**`98.7%`** of foreground pixels within 2 px of target disparity)

## Demo 2: Three Overlapping Bananas

Overlapping objects break much more easily than isolated silhouettes. This three-layer banana bunch was verified both numerically and by human viewing.

| Autostereogram (Parallel View) | Answer Artwork | Independently Decoded Map |
| --- | --- | --- |
| ![Three bananas autostereogram](examples/banana-bunch/banana-bunch-stereo-v4.png) | ![Three bananas answer artwork](examples/banana-bunch/banana-bunch-art.png) | ![Three bananas decoded depth map](examples/banana-bunch/banana-v4-independent.png) |

## Direct Python CLI Usage

Only `numpy` and `Pillow` are required (no OpenCV dependency).

```bash
pip install -r requirements.txt
```

### 1. Generate the Built-In Mount Fuji Demo

```bash
python3 scripts/generate_stereogram.py \
  --preset fuji \
  --palette indigo \
  --out output/fuji-stereo.png \
  --save-depth output/fuji-depth.png \
  --save-art output/fuji-art.png
```

### 2. Generate from Your Own Grayscale Depth Map (White = Near)

```bash
python3 scripts/generate_stereogram.py \
  --depth path/to/depth.png \
  --period 90 \
  --max-disparity 14 \
  --supersample 4 \
  --palette gold \
  --mode parallel \
  --out output/stereo.png
```

- Use `--mode cross` for cross-eye viewing.
- Available palettes (`--palette`): `gold`, `indigo`, `forest`, `coral`, `mono`.

### 3. Verify with the Independent Decoder

```bash
python3 scripts/verify_stereogram.py \
  --image output/fuji-stereo.png \
  --depth output/fuji-depth.png \
  --period 90 \
  --max-disparity 14 \
  --out-decoded output/fuji-decoded.png \
  --sanity-check
```

## Repository Structure

```text
autostereogram-skill/
├── README.md                          # English guide, 6 rules, and demos
├── README.ja.md                       # Japanese guide (日本語版)
├── SKILL.md                           # Agent runbook (Antigravity / Claude Code / Codex)
├── AGENTS.md                          # Agent entry point
├── .agents/skills/autostereogram/     # Auto-discovered skill for Antigravity
│   └── SKILL.md
├── scripts/
│   ├── generate_stereogram.py         # Autostereogram generator (NumPy + Pillow only)
│   └── verify_stereogram.py           # Independent midpoint decoder & shift verifier
├── examples/
│   ├── demo-fuji/                     # Mount Fuji 3-layer demo
│   └── banana-bunch/                  # Three overlapping bananas demo
├── requirements.txt
└── LICENSE                            # MIT License
```

## Reference

- Thimbleby HW, Inglis S, Witten IH. Displaying 3D images: algorithms for single-image random-dot stereograms. *Computer*. 1994;27(10):38-48. https://doi.org/10.1109/2.318576

## License

MIT License

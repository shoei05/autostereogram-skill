---
name: autostereogram
description: >-
  Generate and independently verify single-image autostereograms (SIRDS / parallel-view or cross-eye 3D hidden images)
  from depth maps, layered silhouettes, or built-in presets. Use when asked to create a stereogram, single-image 3D stereogram,
  or 3D hidden-picture illustration, or when pointed to this repository URL.
---

# Autostereogram (SIRDS) Generation & Verification Skill

Generate shift-free, ghost-free single-image autostereograms (単眼立体視 / SIRDS) and verify every output with an independent decoder.

## Core Rules (What NOT to Do)

1. **Never ask an image-generation model to draw an autostereogram directly.** Image generators cannot maintain pixel-exact repeat periods or stereo disparity. Use image generation only for clean foreground artwork/silhouettes; always compute the stereogram deterministically in Python.
2. **Never use one-sided left-to-right pixel copying (`out[x] = out[x - P + d]`).** It shifts the perceived 3D shape laterally and breaks overlapping boundaries.
3. **Never encode overlapping objects separately and composite them.** Always merge all objects back-to-front into a single nearest-surface grayscale depth map before rendering.
4. **Avoid recognizable repeating motifs (flowers, tiles, icons) as the default texture.** Repeating motifs cause false fusion locks. Use fine-grain procedural noise.

## Six Required Conditions (Thimbleby, Inglis & Witten 1994)

| Parameter | Recommended Setting | Why |
| --- | --- | --- |
| Depth map | Single nearest-surface map (white = near, black = far) | Preserves clean occlusion across overlapping layers |
| Correspondence | Centered symmetric (`left = x - s // 2`, `right = left + s`) | Eliminates half-period lateral shift |
| Occlusion | Dual-eye hidden-surface removal (nearest surface wins) | Eliminates double contours / ghosting at boundaries |
| Supersampling | 4x horizontal (`--supersample 4`) downscaled with BOX | Reduces sub-pixel stair-stepping and edge jitter |
| Period & disparity | Parallel view (平行法): `period=90 px`, `max_disparity=14 px` | Comfortable viewing with clear depth separation |
| Guides & texture | Two top guide dots spaced by `P` + fine random grain | Easy eye fusion without false locks |

## Step-by-Step Workflow

### 1. Verify Environment

```bash
python3 -c "import numpy, PIL; print('ok')"
```

If missing, install with `pip install -r requirements.txt` (only `numpy` and `Pillow` are needed; no OpenCV).

### 2. Prepare a Grayscale Depth Map PNG (Using Nano Banana 3 for Complex 3D Subjects)

- **Complex 3D subjects (recommended with Nano Banana 3)**: Ask Nano Banana 3 (or built-in `image-generator`) for a **pure monochrome grayscale 3D Z-depth heightmap** on a completely flat pure pitch-black (`#000000`) background, with brightness strictly encoding proximity (white = nearest, dark gray = farthest, no cast shadows, no outlines, no text). Then crop/pad in Python to `1100 x 610` with at least `95 px` of pure black (`0`) on both left and right edges, and threshold near-black JPEG noise (`< 12`) to `0`.
- **Adding 3D text labels**: Stamp bold uppercase labels (46–66 px, `stroke_width=2`, 1 px Gaussian bevel) into empty black regions of the depth map so they remain legible after decoding.
- **Simple layered scenes**: Composite from back to front onto one nearest-surface depth map (e.g., back 30%, middle 60%, front 90%) with smooth rounded relief.
- Recommended core size: `1100 x 610` (becomes `1140 x 680` with frame and guide dots).
- Convention: black (`0`) = background, white (`255`) = nearest foreground.

### 3. Generate the Autostereogram

Built-in Mount Fuji 3-layer demo:

```bash
python3 scripts/generate_stereogram.py \
  --preset fuji \
  --palette indigo \
  --out output/fuji-stereo.png \
  --save-depth output/fuji-depth.png \
  --save-art output/fuji-art.png
```

From a custom grayscale depth map:

```bash
python3 scripts/generate_stereogram.py \
  --depth output/my-depth.png \
  --period 90 \
  --max-disparity 14 \
  --supersample 4 \
  --palette gold \
  --mode parallel \
  --out output/my-stereo.png
```

- Use `--mode cross` for cross-eye viewing (交差法).
- Palettes (`--palette`): `gold`, `indigo`, `forest`, `coral`, `mono`.

### 4. Verify with the Independent Decoder (Mandatory)

Decode the finished PNG using the separate symmetric-midpoint SAD matcher and check alignment metrics:

```bash
python3 scripts/verify_stereogram.py \
  --image output/my-stereo.png \
  --depth output/my-depth.png \
  --period 90 \
  --max-disparity 14 \
  --out-decoded output/my-decoded.png \
  --sanity-check
```

Pass criteria:
- `sanity_check.detected_dx_px` ≈ `12.0` (within ±2 px), confirming decoder sign and units.
- `alignment.dx_px` ≈ `0` (within ±2 px) and high `corr` (target ≥ 0.85).
- Visually inspect `my-decoded.png` to confirm no doubled contours or missing regions.

### 5. Deliver the 3-Image Set

Present all three to the user (in the user's language):
1. Final stereogram PNG (with viewing tip: for parallel view / 平行法, relax eyes until the two top dots become three and the middle dot overlaps).
2. Answer artwork or depth map PNG.
3. Independently decoded depth map PNG and numeric verification results (`dx_px`, `dy_px`, `corr`, `fg_within_2px_pct`).

## Reference

- Companion article & demos: https://shoei05.com/en/articles/3073/ (JA: https://shoei05.com/articles/3073/)

- Thimbleby HW, Inglis S, Witten IH. Displaying 3D images: algorithms for single-image random-dot stereograms. *Computer*. 1994;27(10):38-48. https://doi.org/10.1109/2.318576

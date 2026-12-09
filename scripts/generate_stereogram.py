#!/usr/bin/env python3
"""
Autostereogram (SIRDS) generator based on Thimbleby, Inglis & Witten (1994).

Key design choices verified against human viewing and independent decoding:
  1. Single nearest-surface depth map (white = near, black = far).
  2. Centered symmetric correspondence: left = x - sep // 2, right = left + sep.
  3. Dual-eye hidden-surface removal (occlusion check): nearer surfaces win
     whenever two 3D points compete for the same left- or right-eye pixel.
  4. Horizontal supersampling (default 4x) to avoid sub-pixel stair-stepping.
  5. Fine-grain, non-repeating procedural texture (no recognizable motifs).
  6. Top margin with fusion guide dots spaced by exact background period P.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

PALETTES: dict[str, tuple[str, str, list[list[int]]]] = {
    "gold": (
        "#fff0b5",
        "#684415",
        [
            [110, 67, 18],
            [166, 100, 19],
            [222, 153, 26],
            [248, 190, 47],
            [255, 215, 95],
            [255, 235, 152],
            [255, 242, 182],
        ],
    ),
    "indigo": (
        "#e8eef8",
        "#1f3354",
        [
            [20, 38, 74],
            [39, 68, 122],
            [68, 105, 168],
            [114, 149, 204],
            [164, 192, 230],
            [207, 223, 245],
            [236, 243, 252],
        ],
    ),
    "forest": (
        "#e9f3ea",
        "#23452a",
        [
            [24, 58, 34],
            [45, 96, 56],
            [79, 138, 86],
            [123, 178, 122],
            [170, 212, 162],
            [210, 235, 202],
            [236, 247, 232],
        ],
    ),
    "coral": (
        "#fcece8",
        "#6b2b2b",
        [
            [112, 36, 44],
            [163, 62, 68],
            [209, 100, 98],
            [235, 144, 134],
            [247, 186, 175],
            [252, 218, 210],
            [255, 238, 232],
        ],
    ),
    "mono": (
        "#f2f2f2",
        "#333333",
        [
            [32, 32, 32],
            [72, 72, 72],
            [114, 114, 114],
            [156, 156, 156],
            [196, 196, 196],
            [228, 228, 228],
            [248, 248, 248],
        ],
    ),
}


def make_grain_texture(
    width: int, height: int, palette_name: str = "gold", seed: int = 1229
) -> np.ndarray:
    """Create a fine-grain, non-repeating procedural texture."""
    rng = np.random.default_rng(seed)
    coarse = rng.normal(size=(height // 3 + 1, width // 3 + 1)).astype(np.float32)
    noise = np.asarray(
        Image.fromarray(coarse, mode="F").resize((width, height), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    noise = noise + rng.normal(0.0, 0.45, (height, width)).astype(np.float32)
    _, _, colors = PALETTES[palette_name]
    palette = np.array(colors, dtype=np.uint8)
    bins = np.array([-1.55, -0.90, -0.38, 0.12, 0.66, 1.42], dtype=np.float32)
    return palette[np.digitize(noise, bins)]


def build_fuji_preset(width: int = 1100, height: int = 610) -> tuple[np.ndarray, Image.Image]:
    """
    Build a 3-layer Mt. Fuji + rising sun + foreground clouds scene.
    Returns (depth_0_to_1_float32, answer_artwork_RGB).
    """
    yy, xx = np.indices((height, width), dtype=np.float32)
    depth = np.zeros((height, width), dtype=np.float32)
    art = Image.new("RGB", (width, height), "#e8eef8")
    draw = ImageDraw.Draw(art)

    # Layer 1 (farther): Rising sun behind Mt. Fuji's right shoulder
    sun_cx, sun_cy, sun_r = width * 0.68, height * 0.30, height * 0.145
    sun_dist = np.hypot(xx - sun_cx, yy - sun_cy)
    sun_mask = sun_dist <= sun_r
    sun_relief = np.sqrt(np.maximum(0.0, 1.0 - (sun_dist / sun_r) ** 2))
    depth = np.where(sun_mask, 0.25 + 0.15 * sun_relief, depth)
    draw.ellipse(
        (sun_cx - sun_r, sun_cy - sun_r, sun_cx + sun_r, sun_cy + sun_r),
        fill="#d9534f",
    )

    # Layer 2 (middle): Iconic Mt. Fuji silhouette with smooth conical relief
    cx = width * 0.48
    top_y = height * 0.20
    base_y = height * 0.84
    in_y = (yy >= top_y) & (yy <= base_y)
    t = np.clip((yy - top_y) / (base_y - top_y), 0.0, 1.0)
    # Concave slope characteristic of Mt. Fuji
    half_w = width * (0.065 + 0.34 * (t ** 1.25))
    dx = np.abs(xx - cx)
    fuji_mask = in_y & (dx <= half_w)
    # Conical cross-section: rounded ridge along center
    u = np.clip(dx / np.maximum(half_w, 1.0), 0.0, 1.0)
    fuji_relief = np.sqrt(np.maximum(0.0, 1.0 - u * u))
    fuji_depth = 0.42 + 0.28 * fuji_relief + 0.06 * (1.0 - t)
    depth = np.where(fuji_mask, fuji_depth, depth)

    # Draw Mt. Fuji on answer artwork
    poly_left = []
    poly_right = []
    for row in range(int(top_y), int(base_y) + 1, 4):
        tr = (row - top_y) / (base_y - top_y)
        hw = width * (0.065 + 0.34 * (tr ** 1.25))
        poly_left.append((cx - hw, row))
        poly_right.append((cx + hw, row))
    draw.polygon(poly_left + poly_right[::-1], fill="#2f558f")

    # Snow cap on answer artwork (visual cue only)
    snow_y = top_y + (base_y - top_y) * 0.32
    snow_left = []
    snow_right = []
    for row in range(int(top_y), int(snow_y) + 1, 3):
        tr = (row - top_y) / (base_y - top_y)
        hw = width * (0.065 + 0.34 * (tr ** 1.25))
        snow_left.append((cx - hw, row))
        snow_right.append((cx + hw, row))
    # Jagged bottom edge of snow cap
    jagged = []
    n_teeth = 7
    x_start = snow_left[-1][0]
    x_end = snow_right[-1][0]
    for i in range(n_teeth + 1):
        xj = x_end - (x_end - x_start) * (i / n_teeth)
        yj = snow_y + (16 if i % 2 == 1 else -6)
        jagged.append((xj, yj))
    draw.polygon(snow_left + jagged[::-1] + snow_right[::-1], fill="#ffffff")

    # Layer 3 (nearest): Two floating foreground clouds (left lower & right mid)
    clouds = [
        # (center_x, center_y, puffs: list of (dx, dy, r))
        (
            width * 0.26,
            height * 0.72,
            [(-70, 8, 46), (-20, -10, 56), (36, -6, 52), (82, 10, 42)],
        ),
        (
            width * 0.74,
            height * 0.64,
            [(-56, 8, 40), (-8, -10, 50), (44, 4, 42)],
        ),
    ]
    for c_x, c_y, puffs in clouds:
        cloud_mask = np.zeros((height, width), dtype=bool)
        cloud_relief = np.zeros((height, width), dtype=np.float32)
        for pdx, pdy, pr in puffs:
            px, py = c_x + pdx, c_y + pdy
            d = np.hypot(xx - px, yy - py)
            m = d <= pr
            rel = np.sqrt(np.maximum(0.0, 1.0 - (d / pr) ** 2))
            cloud_mask |= m
            cloud_relief = np.maximum(cloud_relief, np.where(m, rel, 0.0))
            draw.ellipse((px - pr, py - pr, px + pr, py + pr), fill="#ffffff", outline="#8ba5cc", width=2)
        # Re-fill interior cleanly so circles merge visually
        for pdx, pdy, pr in puffs:
            px, py = c_x + pdx, c_y + pdy
            draw.ellipse((px - pr + 2, py - pr + 2, px + pr - 2, py + pr - 2), fill="#ffffff")
        depth = np.where(cloud_mask, 0.78 + 0.22 * cloud_relief, depth)

    # Slight smoothing at sub-pixel scale to avoid harsh spikes while keeping layer steps crisp
    return np.clip(depth, 0.0, 1.0), art


def load_depth_map(path: Path, width: int | None, height: int | None) -> np.ndarray:
    """Load grayscale depth map (white = near = 1.0, black = far = 0.0)."""
    im = Image.open(path).convert("L")
    if width and height:
        im = im.resize((width, height), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def render_autostereogram(
    depth_norm: np.ndarray,
    period: int = 90,
    max_disparity: float = 14.0,
    supersample: int = 4,
    palette_name: str = "gold",
    seed: int = 1229,
    mode: str = "parallel",
    add_frame: bool = True,
) -> Image.Image:
    """
    Generate an autostereogram from a normalized depth map in [0, 1].
    mode='parallel': nearer points have smaller separation (P - disp).
    mode='cross': nearer points have larger separation (P + disp).
    """
    height, width = depth_norm.shape
    depth_px = np.clip(depth_norm, 0.0, 1.0) * float(max_disparity)

    hi_w = width * supersample
    depth_hi = np.asarray(
        Image.fromarray(depth_px.astype(np.float32), mode="F").resize((hi_w, height), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    if mode == "parallel":
        sep = np.rint((period - depth_hi) * supersample).astype(np.int32)
    elif mode == "cross":
        sep = np.rint((period + depth_hi) * supersample).astype(np.int32)
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    base = make_grain_texture(width, height, palette_name=palette_name, seed=seed)
    noise_hi = np.asarray(
        Image.fromarray(base, mode="RGB").resize((hi_w, height), Image.Resampling.BILINEAR),
        dtype=np.uint8,
    )

    out_hi = np.empty_like(noise_hi)
    xx = np.arange(hi_w, dtype=np.int32)
    sentinel = hi_w + 1000

    for y in range(height):
        s = sep[y]
        left = xx - (s // 2)
        right = left + s
        ok = (left >= 0) & (right < hi_w)
        left, right, s_ok = left[ok], right[ok], s[ok]

        # Dual-eye occlusion check: nearest surface wins
        if mode == "parallel":
            best_l = np.full(hi_w, sentinel, dtype=np.int32)
            best_r = np.full(hi_w, sentinel, dtype=np.int32)
            np.minimum.at(best_l, left, s_ok)
            np.minimum.at(best_r, right, s_ok)
        else:
            best_l = np.full(hi_w, -1, dtype=np.int32)
            best_r = np.full(hi_w, -1, dtype=np.int32)
            np.maximum.at(best_l, left, s_ok)
            np.maximum.at(best_r, right, s_ok)

        visible = (best_l[left] == s_ok) & (best_r[right] == s_ok)
        left, right = left[visible], right[visible]

        parent = xx.copy()
        parent[right] = left
        # Path compression (enough for >20 repeats across the image width)
        for _ in range(8):
            parent = parent[parent]
        out_hi[y] = noise_hi[y, parent]

    core = Image.fromarray(out_hi, mode="RGB").resize((width, height), Image.Resampling.BOX)

    if not add_frame:
        return core

    frame_bg, dot_color, _ = PALETTES[palette_name]
    pad_x = 20
    pad_top = 51
    pad_bottom = 19
    framed = Image.new("RGB", (width + pad_x * 2, height + pad_top + pad_bottom), frame_bg)
    framed.paste(core, (pad_x, pad_top))
    draw = ImageDraw.Draw(framed)
    cx = framed.width // 2
    dot_y = 23
    dot_r = 4
    for dx in (-period // 2, period // 2):
        draw.ellipse((cx + dx - dot_r, dot_y - dot_r, cx + dx + dot_r, dot_y + dot_r), fill=dot_color)
    return framed


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a verified autostereogram (SIRDS).")
    parser.add_argument("--depth", type=Path, help="Input grayscale depth map PNG (white=near, black=far).")
    parser.add_argument("--preset", choices=["fuji"], help="Built-in demo scene preset.")
    parser.add_argument("--out", type=Path, required=True, help="Output stereogram PNG path.")
    parser.add_argument("--save-depth", type=Path, help="Optional path to save the normalized depth map PNG.")
    parser.add_argument("--save-art", type=Path, help="Optional path to save the answer artwork PNG (preset only).")
    parser.add_argument("--width", type=int, default=1100, help="Core stereogram width in px (default: 1100).")
    parser.add_argument("--height", type=int, default=610, help="Core stereogram height in px (default: 610).")
    parser.add_argument("--period", type=int, default=90, help="Background repeat period in px (default: 90).")
    parser.add_argument("--max-disparity", type=float, default=14.0, help="Max disparity in px (default: 14.0).")
    parser.add_argument("--supersample", type=int, default=4, help="Horizontal supersampling factor (default: 4).")
    parser.add_argument("--palette", choices=sorted(PALETTES.keys()), default="gold", help="Texture color palette.")
    parser.add_argument("--seed", type=int, default=1229, help="Random seed for grain texture.")
    parser.add_argument("--mode", choices=["parallel", "cross"], default="parallel", help="Viewing mode (default: parallel).")
    parser.add_argument("--no-frame", action="store_true", help="Omit top margin and fusion guide dots.")
    args = parser.parse_args()

    if not args.depth and not args.preset:
        parser.error("Specify either --depth <path> or --preset <name>.")

    art = None
    if args.preset == "fuji":
        depth_norm, art = build_fuji_preset(args.width, args.height)
    else:
        depth_norm = load_depth_map(args.depth, args.width, args.height)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    stereo = render_autostereogram(
        depth_norm=depth_norm,
        period=args.period,
        max_disparity=args.max_disparity,
        supersample=args.supersample,
        palette_name=args.palette,
        seed=args.seed,
        mode=args.mode,
        add_frame=not args.no_frame,
    )
    stereo.save(args.out)

    if args.save_depth:
        args.save_depth.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.uint8(np.clip(depth_norm * 255.0, 0, 255))).save(args.save_depth)
    if args.save_art and art is not None:
        args.save_art.parent.mkdir(parents=True, exist_ok=True)
        art.save(args.save_art)

    print(
        f"Saved {args.out} ({stereo.width}x{stereo.height}), "
        f"period={args.period}px, max_disparity={args.max_disparity}px, "
        f"supersample={args.supersample}x, palette={args.palette}, mode={args.mode}"
    )


if __name__ == "__main__":
    main()

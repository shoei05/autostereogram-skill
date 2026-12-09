#!/usr/bin/env python3
"""
Independent autostereogram decoder and quantitative alignment verifier.

Uses only NumPy and Pillow (no OpenCV dependency).
Intentionally shares NO encoding logic with generate_stereogram.py.
Decodes disparity directly from the final PNG by symmetric midpoint
local-window SAD matching:
    cost(x, y, d) = mean(|I(x - s/2, y) - I(x + s/2, y)|) over a (win_w x win_h) window,
where s = period - d (parallel mode) or period + d (cross mode).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def crop_core(im: Image.Image, framed: bool, pad_x: int = 20, pad_top: int = 51, pad_bottom: int = 19) -> Image.Image:
    if not framed:
        return im
    return im.crop((pad_x, pad_top, im.width - pad_x, im.height - pad_bottom))


def sample_horizontal_linear(img: np.ndarray, x_coords: np.ndarray) -> np.ndarray:
    """Linearly interpolate a 2D float32 image along the x-axis with edge clamping."""
    w = img.shape[1]
    xc = np.clip(x_coords, 0.0, w - 1.0001)
    x0 = np.floor(xc).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    frac = xc - x0
    return img[:, x0] * (1.0 - frac) + img[:, x1] * frac


def box_blur_2d(arr: np.ndarray, win_w: int, win_h: int) -> np.ndarray:
    """Fast 2D box filter using cumulative sums."""
    pw = win_w // 2
    ph = win_h // 2
    padded = np.pad(arr, ((ph, ph), (pw, pw)), mode="edge")
    # Horizontal pass
    cs_x = np.pad(np.cumsum(padded, axis=1, dtype=np.float64), ((0, 0), (1, 0)))
    h_mean = (cs_x[:, win_w:] - cs_x[:, :-win_w]) / float(win_w)
    # Vertical pass
    cs_y = np.pad(np.cumsum(h_mean, axis=0, dtype=np.float64), ((1, 0), (0, 0)))
    v_mean = (cs_y[win_h:, :] - cs_y[:-win_h, :]) / float(win_h)
    return v_mean.astype(np.float32)


def decode_midpoint_disparity(
    gray: np.ndarray,
    period: int,
    max_disparity: int,
    mode: str = "parallel",
    scale: float = 0.5,
    win_w: int = 5,
    win_h: int = 3,
    min_disparity: int = -4,
) -> np.ndarray:
    """Decode disparity map (in native px) via symmetric midpoint SAD matching."""
    h0, w0 = gray.shape
    new_w = max(1, int(round(w0 * scale)))
    new_h = max(1, int(round(h0 * scale)))
    pix = np.asarray(
        Image.fromarray(gray.astype(np.float32), mode="F").resize((new_w, new_h), Image.Resampling.BOX),
        dtype=np.float32,
    )
    xx = np.arange(new_w, dtype=np.float32)

    disparities = list(range(min_disparity, max_disparity + 1))
    costs = []
    for d in disparities:
        sep = (period - d) * scale if mode == "parallel" else (period + d) * scale
        left = sample_horizontal_linear(pix, xx - sep / 2.0)
        right = sample_horizontal_linear(pix, xx + sep / 2.0)
        costs.append(box_blur_2d(np.abs(left - right), win_w, win_h))

    best_idx = np.argmin(np.stack(costs, axis=0), axis=0)
    disp_small = np.array(disparities, dtype=np.float32)[best_idx]
    disp = np.array(
        Image.fromarray(disp_small, mode="F").resize((w0, h0), Image.Resampling.BILINEAR),
        dtype=np.float32,
        copy=True,
    )

    margin = int(period * 0.65)
    disp[:, :margin] = 0.0
    disp[:, -margin:] = 0.0
    return disp


def measure_shift(decoded: np.ndarray, target_depth_px: np.ndarray, period: int) -> dict[str, float]:
    """Measure global horizontal/vertical shift (dx, dy in native px) and normalized correlation."""
    margin = int(period * 0.75)
    max_search = 24
    # Downsample by 2 for fast exhaustive NCC search over [-max_search, +max_search]
    h, w = target_depth_px.shape
    dec_s = decoded[::2, ::2].astype(np.float64)
    tgt_s = target_depth_px[::2, ::2].astype(np.float64)
    ms = max_search // 2
    mg = margin // 2

    t_y0, t_y1 = ms, tgt_s.shape[0] - ms
    t_x0, t_x1 = mg + ms, tgt_s.shape[1] - mg - ms
    tpl = tgt_s[t_y0:t_y1, t_x0:t_x1]
    tpl_z = tpl - tpl.mean()
    tpl_norm = float(np.sqrt(np.sum(tpl_z * tpl_z))) + 1e-12

    best_corr = -1.0
    best_dx = 0
    best_dy = 0
    for dy in range(-ms, ms + 1):
        for dx in range(-ms, ms + 1):
            patch = dec_s[t_y0 + dy : t_y1 + dy, t_x0 + dx : t_x1 + dx]
            p_z = patch - patch.mean()
            denom = tpl_norm * (float(np.sqrt(np.sum(p_z * p_z))) + 1e-12)
            corr = float(np.sum(tpl_z * p_z) / denom)
            if corr > best_corr:
                best_corr = corr
                best_dx = dx * 2
                best_dy = dy * 2

    valid = np.zeros_like(target_depth_px, dtype=bool)
    valid[:, margin:-margin] = True
    fg = valid & (target_depth_px > 1.0)
    mae_fg = float(np.mean(np.abs(decoded[fg] - target_depth_px[fg]))) if np.any(fg) else 0.0
    within_2px = float(np.mean(np.abs(decoded[fg] - target_depth_px[fg]) <= 2.0) * 100.0) if np.any(fg) else 0.0

    return {
        "dx_px": float(best_dx),
        "dy_px": float(best_dy),
        "corr": round(best_corr, 4),
        "fg_mae_px": round(mae_fg, 2),
        "fg_within_2px_pct": round(within_2px, 1),
    }


def run_sanity_check(period: int = 90, max_disparity: int = 14) -> dict[str, float]:
    """Verify decoder sign & unit using a synthetic rectangle shifted +12 px to the right."""
    from generate_stereogram import render_autostereogram

    h, w = 360, 720
    base_depth = np.zeros((h, w), dtype=np.float32)
    base_depth[90:270, 220:460] = 1.0
    shifted_depth = np.zeros((h, w), dtype=np.float32)
    shifted_depth[90:270, 232:472] = 1.0  # +12 px right

    stereo = render_autostereogram(
        shifted_depth,
        period=period,
        max_disparity=float(max_disparity),
        supersample=4,
        palette_name="mono",
        seed=42,
        mode="parallel",
        add_frame=False,
    )
    decoded = decode_midpoint_disparity(
        np.asarray(stereo.convert("L")),
        period=period,
        max_disparity=max_disparity + 4,
        mode="parallel",
        scale=1.0,
    )
    res = measure_shift(decoded, base_depth * max_disparity, period=period)
    return {"expected_dx_px": 12.0, "detected_dx_px": res["dx_px"], "corr": res["corr"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Independently decode and verify an autostereogram PNG.")
    parser.add_argument("--image", type=Path, help="Stereogram PNG to verify.")
    parser.add_argument("--depth", type=Path, help="Optional ground-truth depth map PNG (white=near).")
    parser.add_argument("--out-decoded", type=Path, help="Optional path to save decoded depth visualization PNG.")
    parser.add_argument("--period", type=int, default=90, help="Background repeat period in px (default: 90).")
    parser.add_argument("--max-disparity", type=int, default=14, help="Expected max disparity in px (default: 14).")
    parser.add_argument("--mode", choices=["parallel", "cross"], default="parallel", help="Viewing mode.")
    parser.add_argument("--no-frame", action="store_true", help="Set if input PNG has no top margin/frame.")
    parser.add_argument("--scale", type=float, default=0.5, help="Decoding scale (default: 0.5).")
    parser.add_argument("--sanity-check", action="store_true", help="Run +12 px known-shift sanity check.")
    args = parser.parse_args()

    report: dict[str, object] = {}

    if args.sanity_check:
        report["sanity_check"] = run_sanity_check(period=args.period, max_disparity=args.max_disparity)

    if args.image:
        im = Image.open(args.image)
        core = crop_core(im, framed=not args.no_frame)
        gray = np.asarray(core.convert("L"))
        decoded = decode_midpoint_disparity(
            gray,
            period=args.period,
            max_disparity=args.max_disparity + 6,
            mode=args.mode,
            scale=args.scale,
        )

        if args.out_decoded:
            args.out_decoded.parent.mkdir(parents=True, exist_ok=True)
            vis = np.uint8(np.clip(decoded / max(1, args.max_disparity) * 255.0, 0, 255))
            Image.fromarray(vis).save(args.out_decoded)

        report["image"] = str(args.image)
        report["core_size"] = [core.width, core.height]
        report["period_px"] = args.period
        report["decoded_min_px"] = round(float(decoded.min()), 2)
        report["decoded_max_px"] = round(float(decoded.max()), 2)

        if args.depth:
            gt = np.asarray(
                Image.open(args.depth).convert("L").resize((core.width, core.height), Image.Resampling.LANCZOS),
                dtype=np.float32,
            ) / 255.0 * float(args.max_disparity)
            report["alignment"] = measure_shift(decoded, gt, period=args.period)

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""
MMV Visual FX Engine v3 (OpenCV + NumPy + Pillow)

Combines all techniques learned from 6 reference edits (including Sheen Clover's
Zora & Yami vs Lucifero MMV, @mar_jukanam, @oki_warui_okami, and Bleach Bankai):
1. Crisp Vivid Manga Shading + Selective Colorization (`violet_trap`, `lucifero_crimson`)
   with clean ink blacks and bright highlights (not muddy/crushed).
2. 2.5D Depth Separation + 3D Perspective Pitch/Yaw Camera Elevation.
3. Split-Screen Face-Off Composer (dual sliding character panels with glowing manga gutter).
4. World-Locked Eye Glow & Anamorphic Streaks (fast local-patch blending).
5. Double-Exposure RGB Ghost Flash + Heartbeat Bass Zoom Pulse + Velocity Blur.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_W = 1080
OUT_H = 1920
FPS = 30

IMPACT_FONT = Path(r"C:\Windows\Fonts\impact.ttf")
ARIAL_BLK_FONT = Path(r"C:\Windows\Fonts\ariblk.ttf")


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    if path.exists():
        return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


# ─── EASING CURVES ────────────────────────────────────────────────────────────
def ease_whip_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return 8.0 * (t ** 4)
    return 1.0 - ((-2.0 * t + 2.0) ** 4) / 2.0


def ease_snap_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3.4


def ease_impact_pop(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 4.2


# ─── CLEAN CINEMA VIGNETTE & GRAIN ────────────────────────────────────────────
@lru_cache(maxsize=4)
def build_cinema_vignette(w: int = OUT_W, h: int = OUT_H) -> np.ndarray:
    """Subtle open-frame edge vignette (preserves full-screen manga clarity)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)

    r_radial = np.sqrt((nx * 0.90) ** 2 + (ny * 0.80) ** 2)
    vig = 1.0 - 0.38 * (np.clip((r_radial - 0.50) / 0.80, 0.0, 1.0) ** 1.7)

    r_super = (np.abs(nx) ** 5.5 + np.abs(ny) ** 5.5) ** (1.0 / 5.5)
    corner = 1.0 - 0.30 * np.clip((r_super - 0.90) / 0.18, 0.0, 1.0)

    mask = np.clip(vig * corner, 0.35, 1.0)
    m_u8 = np.clip(mask * 255.0, 0, 255).astype(np.uint8)
    return np.repeat(m_u8[:, :, None], 3, axis=2)


@lru_cache(maxsize=2)
def build_grain_bank(w: int = OUT_W, h: int = OUT_H, count: int = 8) -> list[np.ndarray]:
    rng = np.random.default_rng(101)
    bank = []
    for _ in range(count):
        g = rng.normal(0.0, 5.5, (h // 2, w // 2, 1)).astype(np.float32)
        g_full = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
        bank.append(np.repeat(g_full[:, :, None], 3, axis=2).astype(np.int16))
    return bank


# ─── VIVID MANGA COLORIZATION & GRADING ───────────────────────────────────────
def stylize_manga_source(
    bgr: np.ndarray,
    tint_mode: str = "vivid_slate",
    glow_bgr: tuple[int, int, int] = (255, 120, 220),
    glow_strength: float = 0.45,
    paper_ceiling: float = 0.84,
) -> np.ndarray:
    """
    Grade manga panels cleanly like Sheen Clover / high-contrast fan colorings:
    - Crisp deep ink blacks + bright legible highlights (never muddy)
    - Selective colorization modes (`violet_trap` for Zora's runes,
      `lucifero_crimson` for Devil King chill/red contrast, `warm_dark`, `cyan_dark`).
    """
    img = bgr.astype(np.float32) / 255.0
    luma = 0.114 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.299 * img[:, :, 2]
    sat_check = np.max(img, axis=2) - np.min(img, axis=2)
    is_mostly_bw = float(np.mean(sat_check)) < 0.08

    if is_mostly_bw:
        norm = np.clip((luma - 0.04) / 0.92, 0.0, 1.0)
        toned = np.power(norm, 1.15) * paper_ceiling + 0.03
        base = np.stack([toned, toned, toned], axis=2)

        if tint_mode == "violet_trap":
            # Electric purple/violet Counter Trap Magic midtones + crisp white highlights
            mid_mask = np.exp(-((norm - 0.55) ** 2) / 0.08)[:, :, None]
            purple_tint = np.array([1.08, 0.62, 0.96], dtype=np.float32)  # BGR
            shadow = np.array([0.16, 0.05, 0.14], dtype=np.float32)
            base = base * (1.0 - 0.55 * mid_mask + 0.55 * mid_mask * purple_tint)
            base = base + (1.0 - norm[:, :, None]) * shadow * 0.22
        elif tint_mode == "lucifero_crimson":
            # Cold silver-blue skin/aura with subtle crimson shadow edge
            hi = np.array([1.02, 0.95, 0.90], dtype=np.float32)
            shadow = np.array([0.08, 0.05, 0.18], dtype=np.float32)
            base = base * hi + (1.0 - norm[:, :, None]) * shadow * 0.28
        elif tint_mode == "cyan_dark":
            hi = np.array([1.06, 0.98, 0.86], dtype=np.float32)
            shadow = np.array([0.16, 0.10, 0.05], dtype=np.float32)
            base = base * hi + (1.0 - norm[:, :, None]) * shadow * 0.26
        elif tint_mode == "warm_dark":
            hi = np.array([0.92, 0.96, 1.04], dtype=np.float32)
            shadow = np.array([0.12, 0.10, 0.08], dtype=np.float32)
            base = base * hi + (1.0 - norm[:, :, None]) * shadow * 0.22
        else:  # vivid_slate
            hi = np.array([1.00, 0.98, 0.96], dtype=np.float32)
            base = base * hi
    else:
        # Colored page (page_008): crisp vibrant contrast
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.24, 0, 255)
        hsv[:, :, 2] = np.clip(hsv[:, :, 2] * 0.94, 0, 255)
        base = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32) / 255.0
        base = np.power(np.clip(base, 0.0, 1.0), 1.08)

    if glow_strength > 0.0:
        hi_mask = np.clip((luma - 0.82) / 0.18, 0.0, 1.0)
        hi_layer = base * hi_mask[:, :, None]
        b1 = cv2.GaussianBlur(hi_layer, (0, 0), sigmaX=5.0, sigmaY=5.0)
        b2 = cv2.GaussianBlur(hi_layer, (0, 0), sigmaX=16.0, sigmaY=16.0)
        tint_vec = np.array(glow_bgr, dtype=np.float32) / 255.0
        bloom = (b1 * 0.50 + b2 * 0.60) * tint_vec[None, None, :]
        base = base + bloom * glow_strength

    return np.clip(base * 255.0, 0, 255).astype(np.uint8)


def build_25d_layers(graded_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Split a graded manga panel into 2.5D parallax planes (`bg_bgr`, `fg_bgr`, `fg_alpha_u8`).
    """
    gray = cv2.cvtColor(graded_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 60, 170)
    dark_ink = (gray < 85).astype(np.uint8) * 255
    combined = cv2.bitwise_or(edges, dark_ink)

    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
    closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, k_close, iterations=2)
    k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    dilated = cv2.dilate(closed, k_dil, iterations=1)

    alpha = cv2.GaussianBlur(dilated.astype(np.float32) / 255.0, (0, 0), sigmaX=10.0, sigmaY=10.0)
    alpha_u8 = np.clip(alpha * 1.15 * 255.0, 0, 255).astype(np.uint8)

    bg_blur = cv2.GaussianBlur(graded_bgr, (0, 0), sigmaX=7.0, sigmaY=7.0)
    bg_bgr = cv2.convertScaleAbs(bg_blur, alpha=0.78, beta=0)

    return bg_bgr, graded_bgr, alpha_u8


# ─── WORLD-LOCKED GLOWING EYES & ANAMORPHIC FLARES (FAST PATCH) ───────────────
def paint_world_flares(
    bgr: np.ndarray,
    flares: list[dict],
    t_sec: float,
) -> np.ndarray:
    """Paint glowing eyes & anamorphic streaks onto local bounding boxes only."""
    if not flares:
        return bgr

    h, w = bgr.shape[:2]
    out = bgr.copy()
    for idx, fl in enumerate(flares):
        cx, cy = int(fl["xy"][0]), int(fl["xy"][1])
        color = np.array(fl.get("color_bgr", (80, 210, 255)), dtype=np.float32) / 255.0
        radius = int(fl.get("radius", 34))
        streak_len = int(fl.get("streak", radius * 4))
        kind = fl.get("kind", "eye")
        pulse = 0.84 + 0.16 * math.sin(t_sec * 18.0 + idx * 1.3)
        strength = float(fl.get("strength", 1.0)) * pulse

        rx = max(radius * 2, streak_len) + 6
        ry = radius * 2 + 6
        x0, x1 = max(0, cx - rx), min(w, cx + rx)
        y0, y1 = max(0, cy - ry), min(h, cy + ry)
        if x1 <= x0 or y1 <= y0:
            continue

        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx = xx - cx
        dy = yy - cy

        r_dist = np.sqrt(dx * dx + dy * dy) / max(1.0, float(radius))
        halo = np.exp(-r_dist * 1.9) * 0.85
        core = np.exp(-r_dist * 5.2) * 1.10

        if streak_len > 0:
            sx = np.abs(dx) / max(1.0, float(streak_len))
            sy = np.abs(dy) / max(1.5, float(radius) * 0.16)
            streak = np.exp(-sx * 2.5) * np.exp(-sy * sy * 2.4) * (0.92 if kind != "eye" else 0.62)
        else:
            streak = 0.0

        energy = (halo + streak) * strength
        white_hot = core * strength

        patch = out[y0:y1, x0:x1].astype(np.float32)
        patch += energy[:, :, None] * color[None, None, :] * 255.0
        patch += white_hot[:, :, None] * 255.0
        out[y0:y1, x0:x1] = np.clip(patch, 0, 255).astype(np.uint8)

    return out


# ─── MOTION BLUR & POST-FX HELPERS ────────────────────────────────────────────
def _directional_blur(img: np.ndarray, dx: float, dy: float) -> np.ndarray:
    mag = math.hypot(dx, dy)
    ksize = int(min(33, max(3, round(mag))))
    if ksize < 5:
        return img
    if ksize % 2 == 0:
        ksize += 1
    kernel = np.zeros((ksize, ksize), dtype=np.float32)
    angle = math.atan2(dy, dx)
    cx = cy = ksize // 2
    half = ksize // 2
    x0 = int(round(cx - math.cos(angle) * half))
    y0 = int(round(cy - math.sin(angle) * half))
    x1 = int(round(cx + math.cos(angle) * half))
    y1 = int(round(cy + math.sin(angle) * half))
    cv2.line(kernel, (x0, y0), (x1, y1), 1.0, thickness=1)
    s = kernel.sum()
    if s > 0:
        kernel /= s
    return cv2.filter2D(img, -1, kernel)


def _radial_zoom_blur(img: np.ndarray, strength: float) -> np.ndarray:
    if strength < 0.015:
        return img
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 2, h // 2), interpolation=cv2.INTER_LINEAR)
    sh, sw = small.shape[:2]
    acc = small.astype(np.float32)
    for i in (1, 2):
        s = 1.0 + strength * (i / 2.0)
        M = np.array([
            [s, 0, (1.0 - s) * sw * 0.5],
            [0, s, (1.0 - s) * sh * 0.5],
        ], dtype=np.float32)
        acc += cv2.warpAffine(small, M, (sw, sh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    blurred = cv2.resize(np.clip(acc / 3.0, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(img, 0.35, blurred, 0.65, 0)


def _chromatic_aberration(img: np.ndarray, shift_px: int) -> np.ndarray:
    if shift_px <= 0:
        return img
    out = img.copy()
    out[:, shift_px:, 2] = img[:, :-shift_px, 2]
    out[:, :-shift_px, 0] = img[:, shift_px:, 0]
    return out


def _apply_hair_wind_warp(
    img: np.ndarray,
    wind_rect: tuple[int, int, int, int],
    t_sec: float,
    amp: float = 5.5,
) -> np.ndarray:
    """
    Animate manga hair/cape strands blowing in the wind inside `wind_rect = (x1, y1, x2, y2)`
    using a smooth feathered sinusoidal displacement field (`cv2.remap`).
    """
    h, w = img.shape[:2]
    x1, y1, x2, y2 = wind_rect
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    rw, rh = x2 - x1, y2 - y1
    if rw < 16 or rh < 16:
        return img

    out = img.copy()
    patch = img[y1:y2, x1:x2]
    yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)

    # Smooth elliptical mask peaking inside the hair/cape region and tapering to 0 at edges
    nx = (xx - rw * 0.5) / (rw * 0.5)
    ny = (yy - rh * 0.5) / (rh * 0.5)
    mask = np.clip(1.0 - (nx * nx + ny * ny), 0.0, 1.0) ** 1.4

    # Traveling wind ripple across hair & cape tips
    dx = amp * mask * (
        0.65 * np.sin(yy * 0.055 - t_sec * 6.8)
        + 0.35 * np.sin(xx * 0.045 - t_sec * 4.9)
    )
    dy = (amp * 0.85) * mask * np.cos(xx * 0.042 - t_sec * 5.6)

    map_x = np.clip(xx + dx, 0, rw - 1).astype(np.float32)
    map_y = np.clip(yy + dy, 0, rh - 1).astype(np.float32)
    out[y1:y2, x1:x2] = cv2.remap(patch, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return out


def _double_exposure_ghost(img: np.ndarray, offset_px: int) -> np.ndarray:
    """Sheen Clover style double-exposure RGB ghost flash on intense face cuts."""
    if offset_px <= 1:
        return img
    M_l = np.float32([[1, 0, -offset_px], [0, 1, 0]])
    M_r = np.float32([[1, 0, offset_px], [0, 1, 0]])
    h, w = img.shape[:2]
    g1 = cv2.warpAffine(img, M_l, (w, h), borderMode=cv2.BORDER_REFLECT_101)
    g2 = cv2.warpAffine(img, M_r, (w, h), borderMode=cv2.BORDER_REFLECT_101)
    ghost = cv2.addWeighted(g1, 0.5, g2, 0.5, 0)
    return cv2.addWeighted(img, 0.72, ghost, 0.28, 0)


# ─── 3D PERSPECTIVE HOMOGRAPHY BUILDER ────────────────────────────────────────
def _perspective_camera_matrix(
    cx: float,
    cy: float,
    scale: float,
    roll_deg: float,
    pitch_deg: float,
    yaw_deg: float,
    shake_x: float,
    shake_y: float,
    out_w: int,
    out_h: int,
) -> np.ndarray:
    rad_r = math.radians(roll_deg)
    cr = math.cos(rad_r) * scale
    sr = math.sin(rad_r) * scale
    M2d = np.array([
        [cr, -sr, -(cr * cx - sr * cy)],
        [sr,  cr, -(sr * cx + cr * cy)],
        [0.0, 0.0, 1.0],
    ], dtype=np.float64)

    if abs(pitch_deg) > 0.05 or abs(yaw_deg) > 0.05:
        f = float(out_h) * 1.45
        p = math.radians(pitch_deg)
        y = math.radians(yaw_deg)
        Rx = np.array([
            [1, 0, 0],
            [0, math.cos(p), -math.sin(p)],
            [0, math.sin(p), math.cos(p)],
        ], dtype=np.float64)
        Ry = np.array([
            [math.cos(y), 0, math.sin(y)],
            [0, 1, 0],
            [-math.sin(y), 0, math.cos(y)],
        ], dtype=np.float64)
        R = Ry @ Rx
        H_tilt = np.array([
            [R[0, 0], R[0, 1], 0.0],
            [R[1, 0], R[1, 1], 0.0],
            [R[2, 0] / f, R[2, 1] / f, 1.0],
        ], dtype=np.float64)
    else:
        H_tilt = np.eye(3, dtype=np.float64)

    T_out = np.array([
        [1.0, 0.0, out_w * 0.5 + shake_x],
        [0.0, 1.0, out_h * 0.5 + shake_y],
        [0.0, 0.0, 1.0],
    ], dtype=np.float64)

    return (T_out @ H_tilt @ M2d).astype(np.float32)


def render_embers_overlay(
    frame: np.ndarray,
    t_global: float,
    color_bgr: tuple[int, int, int] = (230, 110, 255),
    density: int = 18,
) -> np.ndarray:
    if density <= 0:
        return frame
    h, w = frame.shape[:2]
    layer = np.zeros((h // 2, w // 2, 3), dtype=np.float32)
    sw, sh = w // 2, h // 2
    col = (float(color_bgr[0]), float(color_bgr[1]), float(color_bgr[2]))

    for i in range(density):
        seed_x = ((i * 197 + 31) % 1000) / 1000.0
        seed_y = ((i * 353 + 73) % 1000) / 1000.0
        speed_y = 0.16 + (i % 5) * 0.045
        drift_x = math.sin(t_global * 1.5 + i * 0.9) * 0.04
        px = ((seed_x + drift_x) % 1.0) * sw
        py = ((seed_y - t_global * speed_y) % 1.0) * sh
        r = 2 + (i % 3)
        cv2.circle(layer, (int(px), int(py)), r, col, -1, lineType=cv2.LINE_AA)

    glow = cv2.GaussianBlur(layer, (0, 0), sigmaX=3.2, sigmaY=3.2)
    full_glow = cv2.resize(np.clip(glow * 0.80, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.add(frame, full_glow)


# ─── SINGLE-SHOT 2.5D CAMERA RENDERER ─────────────────────────────────────────
def render_25d_camera_frame(
    bg_bgr: np.ndarray,
    fg_bgr: np.ndarray,
    fg_alpha: np.ndarray,
    roi: tuple[int, int, int, int],
    t_norm: float,
    dt_norm: float,
    t_sec_in_shot: float,
    t_rem_in_shot: float,
    t_global: float,
    motion: str = "whip_zoom_in",
    shake_amp: float = 0.0,
    tilt_deg: float = 0.0,
    elev_pitch: float = 0.0,
    elev_yaw: float = 0.0,
    invert_impact: bool = False,
    flash_on_entry: bool = False,
    chromatic_hit: bool = False,
    double_ghost: bool = False,
    beat_pulse: bool = False,
    pulse_bpm: float = 93.8,
    flares: list[dict] | None = None,
    wind_rect: tuple[int, int, int, int] | None = None,
    ember_bgr: tuple[int, int, int] = (230, 110, 255),
    out_w: int = OUT_W,
    out_h: int = OUT_H,
) -> np.ndarray:
    sh, sw = fg_bgr.shape[:2]
    x1, y1, x2, y2 = roi
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(sw, x2), min(sh, y2)
    rw = max(16, x2 - x1)
    rh = max(16, y2 - y1)

    target_aspect = out_w / out_h
    roi_aspect = rw / rh

    if motion in ("whip_pan_lr", "whip_pan_rl"):
        crop_h = float(rh)
        crop_w = crop_h * target_aspect
        if crop_w > rw:
            crop_w = float(rw)
            crop_h = crop_w / target_aspect
        pan_span_x = max(0.0, rw - crop_w)
        p = ease_whip_in_out(t_norm)
        p_prev = ease_whip_in_out(max(0.0, t_norm - dt_norm))
        if motion == "whip_pan_rl":
            p = 1.0 - p
            p_prev = 1.0 - p_prev
        cx_fg = x1 + crop_w * 0.5 + pan_span_x * p
        cx_bg = x1 + crop_w * 0.5 + pan_span_x * (0.5 + (p - 0.5) * 0.52)
        cy_fg = cy_bg = y1 + rh * 0.5
        zoom_fg = 1.04 + 0.06 * ease_snap_out(t_norm)
        zoom_bg = 1.01 + 0.02 * ease_snap_out(t_norm)
        vx = (p - p_prev) * pan_span_x * (out_w / crop_w)
        vy = v_zoom = 0.0

    elif motion in ("whip_pan_ud", "whip_pan_du"):
        crop_w = float(rw)
        crop_h = crop_w / target_aspect
        if crop_h > rh:
            crop_h = float(rh)
            crop_w = crop_h * target_aspect
        pan_span_y = max(0.0, rh - crop_h)
        p = ease_whip_in_out(t_norm)
        p_prev = ease_whip_in_out(max(0.0, t_norm - dt_norm))
        if motion == "whip_pan_du":
            p = 1.0 - p
            p_prev = 1.0 - p_prev
        cx_fg = cx_bg = x1 + rw * 0.5
        cy_fg = y1 + crop_h * 0.5 + pan_span_y * p
        cy_bg = y1 + crop_h * 0.5 + pan_span_y * (0.5 + (p - 0.5) * 0.52)
        zoom_fg = 1.04 + 0.06 * ease_snap_out(t_norm)
        zoom_bg = 1.01 + 0.02 * ease_snap_out(t_norm)
        vy = (p - p_prev) * pan_span_y * (out_h / crop_h)
        vx = v_zoom = 0.0

    elif motion == "whip_zoom_out":
        if roi_aspect > target_aspect:
            crop_h = float(rh)
            crop_w = crop_h * target_aspect
        else:
            crop_w = float(rw)
            crop_h = crop_w / target_aspect
        cx_fg = cx_bg = x1 + rw * 0.5
        cy_fg = cy_bg = y1 + rh * 0.5
        p = ease_snap_out(t_norm)
        p_prev = ease_snap_out(max(0.0, t_norm - dt_norm))
        zoom_fg = 1.28 - 0.25 * p
        zoom_bg = 1.14 - 0.11 * p
        zoom_prev = 1.28 - 0.25 * p_prev
        vx = vy = 0.0
        v_zoom = abs(zoom_fg - zoom_prev)

    else:
        if roi_aspect > target_aspect:
            crop_h = float(rh)
            crop_w = crop_h * target_aspect
        else:
            crop_w = float(rw)
            crop_h = crop_w / target_aspect
        cx_fg = cx_bg = x1 + rw * 0.5
        cy_fg = cy_bg = y1 + rh * 0.5
        p = ease_impact_pop(t_norm) if motion == "punch_zoom" else ease_snap_out(t_norm)
        p_prev = ease_impact_pop(max(0.0, t_norm - dt_norm)) if motion == "punch_zoom" else ease_snap_out(max(0.0, t_norm - dt_norm))
        span = 0.16 if motion == "punch_zoom" else 0.12
        zoom_fg = 1.01 + span * p
        zoom_bg = 1.00 + (span * 0.45) * p
        zoom_prev = 1.01 + span * p_prev
        vx = vy = 0.0
        v_zoom = abs(zoom_fg - zoom_prev)

    # Heartbeat kick pulse synced to track BPM
    if beat_pulse:
        beat_ph = (t_global * (pulse_bpm / 60.0)) % 1.0
        zoom_fg += 0.065 * math.exp(-beat_ph * 7.5)
        zoom_bg += 0.03 * math.exp(-beat_ph * 7.5)

    # Entry overshoot snap & exit rush blur
    if t_sec_in_shot < 0.09:
        k = 1.0 - (t_sec_in_shot / 0.09)
        zoom_fg += 0.09 * (k ** 2)
    if t_rem_in_shot < 0.07:
        k = 1.0 - (t_rem_in_shot / 0.07)
        zoom_fg += 0.10 * (k ** 2)

    bob_y = math.sin(t_global * 3.3) * 4.5
    bob_x = math.cos(t_global * 2.4) * 3.0

    shake_x = shake_y = shake_rot = 0.0
    if shake_amp > 0.0 and t_sec_in_shot < 0.30:
        decay = math.exp(-t_sec_in_shot * 14.0)
        shake_x = shake_amp * decay * math.sin(t_sec_in_shot * 72.0)
        shake_y = shake_amp * 0.72 * decay * math.cos(t_sec_in_shot * 56.0)
        shake_rot = (shake_amp * 0.05) * decay * math.sin(t_sec_in_shot * 48.0)

    roll_deg = tilt_deg * math.sin(t_norm * math.pi) + shake_rot
    pitch_cur = elev_pitch * (0.65 + 0.35 * math.sin(t_norm * math.pi))
    yaw_cur = elev_yaw * math.cos(t_norm * math.pi * 0.5)

    fg_lit = paint_world_flares(fg_bgr, flares or [], t_global) if flares else fg_bgr
    if wind_rect is not None:
        fg_lit = _apply_hair_wind_warp(fg_lit, wind_rect, t_global, amp=6.0)

    scale_bg = (out_h / crop_h) * zoom_bg
    H_bg = _perspective_camera_matrix(
        cx_bg, cy_bg, scale_bg,
        roll_deg * 0.5, pitch_cur * 0.5, yaw_cur * 0.5,
        shake_x * 0.45, shake_y * 0.45,
        out_w, out_h,
    )
    warped_bg = cv2.warpPerspective(
        bg_bgr, H_bg, (out_w, out_h),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101,
    )

    scale_fg = (out_h / crop_h) * zoom_fg
    H_fg = _perspective_camera_matrix(
        cx_fg, cy_fg, scale_fg,
        roll_deg, pitch_cur, yaw_cur,
        shake_x + bob_x, shake_y + bob_y,
        out_w, out_h,
    )
    warped_fg = cv2.warpPerspective(
        fg_lit, H_fg, (out_w, out_h),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101,
    )
    # Half-res alpha warp + fast uint16 blend (~4x faster than float32 full-res warp)
    S_half = np.array([[0.5, 0.0, 0.0], [0.0, 0.5, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    warped_a_half = cv2.warpPerspective(
        fg_alpha, S_half @ H_fg, (out_w // 2, out_h // 2),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
    )
    warped_a = cv2.resize(warped_a_half, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
    a3 = cv2.cvtColor(warped_a, cv2.COLOR_GRAY2BGR).astype(np.uint16)
    frame = ((warped_bg.astype(np.uint16) * (255 - a3) + warped_fg.astype(np.uint16) * a3) >> 8).astype(np.uint8)

    if abs(vx) > 4.0 or abs(vy) > 4.0:
        frame = _directional_blur(frame, vx * 0.50, vy * 0.50)
    blur_z = v_zoom * 1.3 + (0.04 if (t_sec_in_shot < 0.065 or t_rem_in_shot < 0.065) else 0.0)
    if blur_z > 0.022:
        frame = _radial_zoom_blur(frame, min(0.08, blur_z))

    if double_ghost and t_sec_in_shot < 0.22:
        off = int(round(24.0 * math.exp(-t_sec_in_shot * 12.0)))
        frame = _double_exposure_ghost(frame, off)

    if chromatic_hit and t_sec_in_shot < 0.20:
        shift = int(round(10.0 * math.exp(-t_sec_in_shot * 12.0)))
        frame = _chromatic_aberration(frame, shift)

    frame = render_embers_overlay(frame, t_global, color_bgr=ember_bgr, density=16)
    frame = cv2.multiply(frame, build_cinema_vignette(out_w, out_h), scale=1.0 / 255.0)
    grain_bank = build_grain_bank(out_w, out_h)
    frame = np.clip(frame.astype(np.int16) + grain_bank[int(t_global * FPS) % len(grain_bank)], 0, 255).astype(np.uint8)

    if invert_impact and t_sec_in_shot < 0.068:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        inv = cv2.convertScaleAbs(255 - gray, alpha=1.35, beta=-48)
        frame = cv2.cvtColor(inv, cv2.COLOR_GRAY2BGR)
    elif flash_on_entry and t_sec_in_shot < 0.10:
        alpha = max(0.0, 1.0 - t_sec_in_shot / 0.10) * 0.70
        frame = cv2.convertScaleAbs(frame, alpha=(1.0 - alpha), beta=(255.0 * alpha))

    return frame


# ─── SPLIT-SCREEN FACE-OFF COMPOSER (SHEEN CLOVER 01:02 / 01:03 STYLE) ────────
def render_split_faceoff_frame(
    panel_a: np.ndarray,
    roi_a: tuple[int, int, int, int],
    flares_a: list[dict],
    panel_b: np.ndarray,
    roi_b: tuple[int, int, int, int],
    flares_b: list[dict],
    t_norm: float,
    t_sec_in_shot: float,
    t_global: float,
    split_mode: str = "horizontal",
    shake_amp: float = 18.0,
    ember_bgr: tuple[int, int, int] = (230, 110, 255),
    out_w: int = OUT_W,
    out_h: int = OUT_H,
) -> np.ndarray:
    """
    Render two opposing character face-off panels sliding into a crisp
    manga split-screen (`horizontal` top/bottom or `vertical` left/right)
    with a glowing white/black gutter divider and eye flares on both sides.
    """
    def _sample_half(src: np.ndarray, roi: tuple[int, int, int, int], flares: list[dict], hw: int, hh: int, slide_sign: float) -> np.ndarray:
        lit = paint_world_flares(src, flares, t_global) if flares else src
        x1, y1, x2, y2 = roi
        rw = max(16, x2 - x1)
        rh = max(16, y2 - y1)
        scale = max(hw / rw, hh / rh) * (1.03 + 0.10 * ease_snap_out(t_norm))
        slide = (1.0 - ease_snap_out(min(1.0, t_norm * 3.0))) * 140.0 * slide_sign
        cx = (x1 + x2) * 0.5
        cy = (y1 + y2) * 0.5
        M = _perspective_camera_matrix(cx, cy, scale, 0.0, 0.0, 0.0, slide, 0.0, hw, hh)
        return cv2.warpPerspective(lit, M, (hw, hh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    frame = np.zeros((out_h, out_w, 3), dtype=np.uint8)
    if split_mode == "vertical":
        hw = out_w // 2
        left = _sample_half(panel_a, roi_a, flares_a, hw, out_h, -1.0)
        right = _sample_half(panel_b, roi_b, flares_b, out_w - hw, out_h, 1.0)
        frame[:, :hw] = left
        frame[:, hw:] = right
        cv2.line(frame, (hw, 0), (hw, out_h), (10, 10, 10), thickness=16)
        cv2.line(frame, (hw, 0), (hw, out_h), (255, 255, 255), thickness=6)
    else:
        hh = out_h // 2
        top = _sample_half(panel_a, roi_a, flares_a, out_w, hh, -1.0)
        bot = _sample_half(panel_b, roi_b, flares_b, out_w, out_h - hh, 1.0)
        frame[:hh, :] = top
        frame[hh:, :] = bot
        cv2.line(frame, (0, hh), (out_w, hh), (10, 10, 10), thickness=16)
        cv2.line(frame, (0, hh), (out_w, hh), (255, 255, 255), thickness=6)

    if shake_amp > 0.0 and t_sec_in_shot < 0.28:
        decay = math.exp(-t_sec_in_shot * 14.0)
        sx = shake_amp * decay * math.sin(t_sec_in_shot * 70.0)
        sy = shake_amp * 0.7 * decay * math.cos(t_sec_in_shot * 54.0)
        M_s = np.float32([[1, 0, sx], [0, 1, sy]])
        frame = cv2.warpAffine(frame, M_s, (out_w, out_h), borderMode=cv2.BORDER_REFLECT_101)

    if t_sec_in_shot < 0.18:
        frame = _chromatic_aberration(frame, int(round(9.0 * math.exp(-t_sec_in_shot * 12.0))))
        frame = _double_exposure_ghost(frame, int(round(16.0 * math.exp(-t_sec_in_shot * 12.0))))

    frame = render_embers_overlay(frame, t_global, color_bgr=ember_bgr, density=14)
    frame = cv2.multiply(frame, build_cinema_vignette(out_w, out_h), scale=1.0 / 255.0)
    if t_sec_in_shot < 0.08:
        a = (1.0 - t_sec_in_shot / 0.08) * 0.60
        frame = cv2.convertScaleAbs(frame, alpha=(1.0 - a), beta=(255.0 * a))
    return frame


# ─── KINETIC GLOWING TYPOGRAPHY OVERLAYS ──────────────────────────────────────
def _draw_glow_text_pil(
    canvas_size: tuple[int, int],
    text: str,
    pos: tuple[int, int],
    font: ImageFont.FreeTypeFont,
    fill_rgba: tuple[int, int, int, int],
    glow_rgba: tuple[int, int, int, int],
    glow_radius: int = 12,
    anchor: str = "mm",
) -> Image.Image:
    glow_layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow_layer)
    g_draw.text(pos, text, font=font, fill=glow_rgba, anchor=anchor)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(glow_radius))

    txt_layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(txt_layer)
    t_draw.text(pos, text, font=font, fill=fill_rgba, stroke_width=3, stroke_fill=(0, 0, 0, 230), anchor=anchor)
    return Image.alpha_composite(glow_layer, txt_layer)


@lru_cache(maxsize=8)
def build_intro_title_card(
    side_word: str,
    main_line1: str,
    main_line2: str,
    sub_line: str,
    w: int = OUT_W,
    h: int = OUT_H,
) -> np.ndarray:
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    side_font = _load_font(IMPACT_FONT, 64)
    side_canvas = _draw_glow_text_pil(
        (520, 140),
        side_word.upper(),
        (260, 70),
        side_font,
        fill_rgba=(255, 225, 110, 245),
        glow_rgba=(255, 165, 0, 190),
        glow_radius=14,
        anchor="mm",
    )
    side_rot = side_canvas.rotate(90, expand=True)
    layer.alpha_composite(side_rot, dest=(54, h - 670))

    f_big = _load_font(IMPACT_FONT, 108)
    f_mid = _load_font(IMPACT_FONT, 72)
    f_sub = _load_font(IMPACT_FONT, 60)

    l1 = _draw_glow_text_pil(
        (w, h), main_line1.upper(), (195, h - 600), f_big,
        fill_rgba=(255, 215, 70, 255), glow_rgba=(255, 145, 0, 210), glow_radius=16, anchor="lm"
    )
    l2 = _draw_glow_text_pil(
        (w, h), main_line2.upper(), (195, h - 500), f_mid,
        fill_rgba=(245, 245, 245, 255), glow_rgba=(255, 210, 120, 160), glow_radius=10, anchor="lm"
    )
    l3 = _draw_glow_text_pil(
        (w, h), sub_line.upper(), (195, h - 425), f_sub,
        fill_rgba=(245, 245, 245, 255), glow_rgba=(255, 210, 120, 160), glow_radius=10, anchor="lm"
    )
    for overlay in (l1, l2, l3):
        layer = Image.alpha_composite(layer, overlay)

    return np.array(layer, dtype=np.uint8)


@lru_cache(maxsize=16)
def build_popup_word_card(word: str, w: int = OUT_W, h: int = OUT_H) -> np.ndarray:
    font = _load_font(IMPACT_FONT, 128)
    img = _draw_glow_text_pil(
        (w, h),
        word.upper(),
        (w // 2, int(h * 0.65)),
        font,
        fill_rgba=(255, 255, 255, 255),
        glow_rgba=(195, 120, 255, 235),
        glow_radius=20,
        anchor="mm",
    )
    return np.array(img, dtype=np.uint8)


@lru_cache(maxsize=4)
def build_acknowledge_card(text: str, w: int = OUT_W, h: int = OUT_H) -> np.ndarray:
    """Dramatic Sheen-Clover style closing line (`I... ACKNOWLEDGE YOU.`)."""
    font = _load_font(IMPACT_FONT, 86)
    img = _draw_glow_text_pil(
        (w, h),
        text,
        (w // 2, int(h * 0.74)),
        font,
        fill_rgba=(255, 255, 255, 255),
        glow_rgba=(255, 65, 65, 220),
        glow_radius=18,
        anchor="mm",
    )
    return np.array(img, dtype=np.uint8)


@lru_cache(maxsize=4)
def build_watermark_badge(tag: str, w: int = OUT_W, h: int = OUT_H) -> np.ndarray:
    font = _load_font(ARIAL_BLK_FONT, 26)
    img = _draw_glow_text_pil(
        (w, h),
        tag,
        (w // 2, h - 135),
        font,
        fill_rgba=(235, 235, 235, 160),
        glow_rgba=(0, 0, 0, 170),
        glow_radius=6,
        anchor="mm",
    )
    return np.array(img, dtype=np.uint8)


def composite_rgba_onto_bgr(
    bgr: np.ndarray,
    rgba: np.ndarray,
    opacity: float = 1.0,
    scale: float = 1.0,
    offset_xy: tuple[int, int] = (0, 0),
) -> np.ndarray:
    if opacity <= 0.01:
        return bgr
    h, w = bgr.shape[:2]
    ov = rgba
    if abs(scale - 1.0) > 0.005 or offset_xy != (0, 0):
        ox, oy = offset_xy
        M = np.array([
            [scale, 0, (1.0 - scale) * w * 0.5 + ox],
            [0, scale, (1.0 - scale) * h * 0.5 + oy],
        ], dtype=np.float32)
        ov = cv2.warpAffine(rgba, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)

    ys, xs = np.nonzero(ov[:, :, 3])
    if len(ys) == 0:
        return bgr
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    out = bgr.copy()
    sub_ov = ov[y0:y1, x0:x1]
    alpha = (sub_ov[:, :, 3:4].astype(np.float32) / 255.0) * opacity
    ov_bgr = sub_ov[:, :, [2, 1, 0]].astype(np.float32)
    dst = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = np.clip(dst * (1.0 - alpha) + ov_bgr * alpha, 0, 255).astype(np.uint8)
    return out

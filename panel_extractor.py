"""
Panel Extractor — Detects individual panels from full comic book pages,
extracts them, and crops each to fill the full 1080x1920 (9:16) vertical frame.

Two strategies working together:
  A) OpenCV contour-based panel detection (for clean layouts with gutters)
  B) Directorial ROI crops (manual region-of-interest coordinates per story beat)

The goal: ZERO blur padding. Every pixel of the 1080x1920 frame is filled with
actual comic artwork.
"""
import cv2
import numpy as np
from pathlib import Path
from PIL import Image


# ─── Target dimensions ───
TARGET_W = 1080
TARGET_H = 1920
TARGET_RATIO = TARGET_W / TARGET_H  # 0.5625 (9:16)


# ─── STRATEGY A: Automatic Panel Detection (OpenCV) ─────────────────

def detect_panels(page_path: str | Path, min_area_ratio: float = 0.03) -> list[dict]:
    """
    Detect individual panel bounding boxes from a comic page using contour detection.

    Returns list of dicts: [{"x", "y", "w", "h", "area"}, ...] sorted top-to-bottom,
    left-to-right (reading order).
    """
    img = cv2.imread(str(page_path))
    if img is None:
        raise FileNotFoundError(f"Cannot open: {page_path}")

    h, w = img.shape[:2]
    total_area = h * w
    min_area = total_area * min_area_ratio

    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Apply binary threshold — comic gutters are usually white/near-white
    # Use an inverted threshold: panels (dark) become white, gutters become black
    _, thresh = cv2.threshold(gray, 230, 255, cv2.THRESH_BINARY_INV)

    # Morphological closing to merge nearby content within a panel
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=3)

    # Find external contours
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    panels = []
    for c in contours:
        x, y, bw, bh = cv2.boundingRect(c)
        area = bw * bh
        if area >= min_area and bw > 50 and bh > 50:
            panels.append({"x": x, "y": y, "w": bw, "h": bh, "area": area})

    # Sort by reading order: top-to-bottom, then left-to-right
    # Group panels by rows (y within 8% of page height)
    row_threshold = h * 0.08
    panels.sort(key=lambda p: p["y"])

    rows = []
    current_row = []
    current_y = -9999
    for p in panels:
        if abs(p["y"] - current_y) > row_threshold and current_row:
            rows.append(sorted(current_row, key=lambda pp: pp["x"]))
            current_row = [p]
            current_y = p["y"]
        else:
            current_row.append(p)
            if current_y < 0:
                current_y = p["y"]
    if current_row:
        rows.append(sorted(current_row, key=lambda pp: pp["x"]))

    sorted_panels = []
    for row in rows:
        sorted_panels.extend(row)

    return sorted_panels


def visualize_panels(page_path: str | Path, panels: list[dict], output_path: str | Path):
    """Draw detected panel bounding boxes on the page for debugging."""
    img = cv2.imread(str(page_path))
    for i, p in enumerate(panels):
        color = (0, 255, 0)
        cv2.rectangle(img, (p["x"], p["y"]), (p["x"] + p["w"], p["y"] + p["h"]), color, 3)
        cv2.putText(img, f"P{i+1}", (p["x"] + 10, p["y"] + 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
    cv2.imwrite(str(output_path), img)
    print(f"Debug panel map saved: {output_path}")


# ─── STRATEGY B: Full-Frame 9:16 Crop (Fill, No Padding) ────────────

def crop_panel_fullframe(
    page_path: str | Path,
    panel: dict,
    output_path: str | Path,
    padding_pct: float = 0.05,
) -> Path:
    """
    Extract a single panel region from a comic page and scale it to FILL
    the entire 1080x1920 frame. No blur padding — pure artwork edge-to-edge.

    If the panel's aspect ratio doesn't match 9:16, it intelligently expands
    the crop region into surrounding artwork (gutter/adjacent panels) to
    capture more context, or center-crops the panel to 9:16.

    Args:
        page_path: Path to the full comic page image.
        panel: Dict with x, y, w, h of the detected panel.
        output_path: Where to save the 1080x1920 result.
        padding_pct: Extra breathing room around the panel (5% default).
    """
    img = Image.open(page_path).convert("RGB")
    page_w, page_h = img.size

    # 1. Start with the panel bounding box + padding
    pad_x = int(panel["w"] * padding_pct)
    pad_y = int(panel["h"] * padding_pct)

    crop_x1 = max(0, panel["x"] - pad_x)
    crop_y1 = max(0, panel["y"] - pad_y)
    crop_x2 = min(page_w, panel["x"] + panel["w"] + pad_x)
    crop_y2 = min(page_h, panel["y"] + panel["h"] + pad_y)

    crop_w = crop_x2 - crop_x1
    crop_h = crop_y2 - crop_y1
    crop_ratio = crop_w / crop_h

    # 2. Adjust crop region to match 9:16 (0.5625) aspect ratio
    if crop_ratio > TARGET_RATIO:
        # Panel is too wide — expand height to match
        needed_h = int(crop_w / TARGET_RATIO)
        expand = needed_h - crop_h
        # Expand symmetrically, clamped to page bounds
        crop_y1 = max(0, crop_y1 - expand // 2)
        crop_y2 = min(page_h, crop_y1 + needed_h)
        # If we hit the bottom edge, adjust top
        if crop_y2 - crop_y1 < needed_h:
            crop_y1 = max(0, crop_y2 - needed_h)
    elif crop_ratio < TARGET_RATIO:
        # Panel is too tall — expand width to match
        needed_w = int(crop_h * TARGET_RATIO)
        expand = needed_w - crop_w
        crop_x1 = max(0, crop_x1 - expand // 2)
        crop_x2 = min(page_w, crop_x1 + needed_w)
        if crop_x2 - crop_x1 < needed_w:
            crop_x1 = max(0, crop_x2 - needed_w)

    # 3. Extract the region
    region = img.crop((crop_x1, crop_y1, crop_x2, crop_y2))

    # 4. Final scale to exactly 1080x1920, using cover crop if ratio still off
    region = _cover_crop_to_target(region)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    region.save(str(output_path), quality=95)
    return output_path


def crop_roi_fullframe(
    page_path: str | Path,
    roi: tuple[int, int, int, int],
    output_path: str | Path,
) -> Path:
    """
    Extract an arbitrary region-of-interest (x1, y1, x2, y2) from a comic page
    and scale it to fill the full 1080x1920 frame using cover-crop.
    """
    img = Image.open(page_path).convert("RGB")
    x1, y1, x2, y2 = roi
    region = img.crop((x1, y1, x2, y2))
    region = _cover_crop_to_target(region)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    region.save(str(output_path), quality=95)
    return output_path


def _cover_crop_to_target(region: Image.Image) -> Image.Image:
    """Scale an image to FILL 1080x1920 exactly (cover-crop, no padding)."""
    rw, rh = region.size
    scale = max(TARGET_W / rw, TARGET_H / rh)
    scaled_w = int(rw * scale)
    scaled_h = int(rh * scale)
    region = region.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
    left = (scaled_w - TARGET_W) // 2
    top = (scaled_h - TARGET_H) // 2
    return region.crop((left, top, left + TARGET_W, top + TARGET_H))


# ─── Full Pipeline: Page → Detected Panels → Full-Frame Scenes ──────

def extract_fullframe_scenes(
    page_path: str | Path,
    output_dir: str | Path,
    min_area_ratio: float = 0.03,
    padding_pct: float = 0.05,
) -> list[Path]:
    """
    Takes a full comic page, detects panels, and exports each as a
    full-frame 1080x1920 scene (no blur padding).

    Returns list of output scene paths in reading order.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    panels = detect_panels(page_path, min_area_ratio)
    print(f"Detected {len(panels)} panels in {Path(page_path).name}")

    scenes = []
    for i, panel in enumerate(panels):
        scene_path = output_dir / f"scene_{i+1:02d}.jpg"
        crop_panel_fullframe(page_path, panel, scene_path, padding_pct)
        print(f"  → Scene {i+1}: panel ({panel['w']}×{panel['h']}) → full-frame {TARGET_W}×{TARGET_H}")
        scenes.append(scene_path)

    return scenes


# ─── DIRECTORIAL ROI MAP ─────────────────────────────────────────────
# Each story defines its shot-by-shot ROI crops with specific coordinates
# on source comic pages, creating precise cinematic framing.

def extract_directorial_scenes(
    roi_map: list[dict],
    output_dir: str | Path,
) -> list[Path]:
    """
    Given a directorial ROI map (list of shot dicts), extract each shot
    as a full-frame 1080x1920 scene.

    Each dict: {
        "source": "path/to/page.jpg",
        "roi": (x1, y1, x2, y2),  # coordinates on the source page
        "name": "Shot description"
    }
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    scenes = []

    for i, shot in enumerate(roi_map):
        scene_path = output_dir / f"scene_{i+1:02d}.jpg"
        crop_roi_fullframe(shot["source"], shot["roi"], scene_path)
        name = shot.get("name", f"Shot {i+1}")
        print(f"  🎬 Scene {i+1}: {name}")
        scenes.append(scene_path)

    return scenes


# ─── DOCTOR DOOM vs THANOS — Directorial ROI Map ─────────────────────
# Source images: panel_1.jpg (728x1119), panel_full_page.jpg (728x1629),
# doom_spine_rip.jpg (663x767)

DOOM_ROI_MAP = [
    {
        # Shot 1 — HOOK: God Emperor Doom with army, wide establishing shot
        # Top half of panel_1 — Doom in white cloak towering over battlefield
        # Shifted right to center on Doom's imposing figure
        "source": "temp/doom_panels/panel_1.jpg",
        "roi": (100, 0, 728, 500),
        "name": "Hook: God Emperor Doom with army",
    },
    {
        # Shot 2 — CONTEXT: Thanos confrontation — "ENOUGH!" + Doom standoff
        # Bottom half of panel_1 — Thanos yelling ENOUGH (left), Doom facing him (right)
        # Wider crop to show the confrontation between both characters
        "source": "temp/doom_panels/panel_1.jpg",
        "roi": (0, 460, 728, 1119),
        "name": "Context: Thanos arrives — ENOUGH! vs Doom",
    },
    {
        # Shot 3 — DIALOGUE: Thanos extreme close-up face ("weak god, pretender")
        # Top portion of panel_full_page — Thanos's menacing face fills frame
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (50, 0, 680, 380),
        "name": "Dialogue: Thanos close-up — weak god, pretender",
    },
    {
        # Shot 4 — STANDOFF: Doom's cold mask + Gauntlet question
        # Left-center of panel_full_page — Doom in cloak confronting Thanos
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 350, 400, 680),
        "name": "Standoff: Doom asks about the Infinity Gauntlet",
    },
    {
        # Shot 5 — CONFLICT: Thanos grinning smirk ("I remain Thanos")
        # Right-center of panel_full_page — Thanos's sinister grin close-up
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (330, 370, 728, 680),
        "name": "Conflict: Thanos smirks — I remain Thanos",
    },
    {
        # Shot 6 — ACTION: Doom punches into Thanos ("HURK!")
        # Span from dialogue panels into the action panel to avoid white gutter
        # This captures both the confrontation moment and the HURK strike
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 580, 728, 960),
        "name": "Action: Doom strikes — HURK!",
    },
    {
        # Shot 7 — CLIMAX: Doom holds Thanos's spine and skull ("That appears... untrue")
        # Bottom splash of panel_full_page — the iconic spine-rip
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 920, 728, 1629),
        "name": "Climax: Doom rips spine — That appears... untrue",
    },
]


# ─── CLI test ────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("TESTING DIRECTORIAL ROI EXTRACTION — Doctor Doom vs Thanos")
    print("=" * 60)

    output_dir = Path("temp/doom_fullframe_scenes")
    scenes = extract_directorial_scenes(DOOM_ROI_MAP, output_dir)
    print(f"\n✅ Exported {len(scenes)} full-frame scenes to {output_dir}")

    # Verify dimensions
    for s in scenes:
        img = Image.open(s)
        print(f"  {s.name}: {img.size[0]}×{img.size[1]}")

"""
Cinematic Traversal Engine — Camera movements that fill the 9:16 frame
while revealing the COMPLETE comic panel content.

Instead of cropping panels to 9:16 (losing content), or blur-padding (wasting frame),
this engine scales panels LARGE and uses a moving 9:16 crop window to PAN across
the full artwork. The viewer sees ALL content by the end of each shot.

For wide horizontal panels: scale to fill height → horizontal crop-pan
For tall vertical panels: scale to fill width → vertical crop-pan or push-in
For near-9:16 panels: standard zoompan push-in

Uses FFmpeg crop filter with continuous expressions for smooth sub-pixel motion.
"""
import subprocess
import math
from pathlib import Path
from PIL import Image

# Target output
OUT_W = 1080
OUT_H = 1920
FPS = 30
ASPECT_916 = OUT_W / OUT_H  # 0.5625

# 4K working canvas for the crop window
CANVAS_W = 4320
CANVAS_H = 7680


def classify_panel(panel_path: str | Path) -> dict:
    """Analyze a panel image and determine the optimal camera strategy."""
    img = Image.open(panel_path)
    pw, ph = img.size
    ratio = pw / ph  # >0.5625 means wider than 9:16

    if ratio > 0.85:
        # Wide horizontal panel — needs horizontal pan to show all content
        strategy = "hpan"
    elif ratio < 0.45:
        # Very tall panel — needs vertical pan
        strategy = "vpan"
    elif ratio < ASPECT_916 * 0.95:
        # Taller than 9:16 — vertical pan or push-in
        strategy = "vpan"
    else:
        # Close to 9:16 — push-in works fine
        strategy = "push_in"

    return {
        "path": str(panel_path),
        "width": pw,
        "height": ph,
        "ratio": ratio,
        "strategy": strategy,
    }


def build_traversal_filter(
    panel_info: dict,
    duration: float,
    motion_type: str | None = None,
    zoom_extra: float = 0.0,
) -> str:
    """
    Build an FFmpeg filter chain that fills the 1080x1920 frame with artwork
    and pans across the FULL panel content during the shot.

    Returns the -vf filter string.
    """
    pw = panel_info["width"]
    ph = panel_info["height"]
    ratio = panel_info["ratio"]
    strategy = motion_type or panel_info["strategy"]
    frames = int(duration * FPS)

    if strategy == "hpan":
        # ── HORIZONTAL PAN ──────────────────────────────────────
        # Scale panel so height fills the 4K canvas height (7680)
        # Width will be wider than 4320 → crop window pans left to right
        scale_factor = CANVAS_H / ph
        scaled_w = int(pw * scale_factor) // 2 * 2  # Force even
        scaled_h = CANVAS_H

        # The crop window is 4320×7680 (9:16 at 4K) sliding horizontally
        pan_range = max(0, scaled_w - CANVAS_W)

        if pan_range < 10:
            # Panel barely wider than 9:16, use push-in instead
            return _build_pushin_filter(frames, zoom_extra)

        # Smooth horizontal pan: x goes from 0 to pan_range
        # NOTE: In FFmpeg crop filter, frame counter is 'n' (not 'on' which is zoompan-only)
        # trunc() ensures integer pixel coordinates for smooth motion
        vf = (
            f"scale={scaled_w}:{scaled_h},"
            f"crop=w={CANVAS_W}:h={CANVAS_H}:"
            f"x='trunc({pan_range}*(n/{frames}))':"
            f"y=0,"
            f"scale={OUT_W}:{OUT_H}"
        )
        return vf

    elif strategy == "vpan":
        # ── VERTICAL PAN ────────────────────────────────────────
        # Scale panel so width fills 4320, height overflows → pan top to bottom
        scale_factor = CANVAS_W / pw
        scaled_w = CANVAS_W
        scaled_h = int(ph * scale_factor) // 2 * 2  # Force even

        pan_range = max(0, scaled_h - CANVAS_H)

        if pan_range < 10:
            return _build_pushin_filter(frames, zoom_extra)

        vf = (
            f"scale={scaled_w}:{scaled_h},"
            f"crop=w={CANVAS_W}:h={CANVAS_H}:"
            f"x=0:"
            f"y='trunc({pan_range}*(n/{frames}))',"
            f"scale={OUT_W}:{OUT_H}"
        )
        return vf

    elif strategy == "hpan_reverse":
        # Horizontal pan right to left
        scale_factor = CANVAS_H / ph
        scaled_w = int(pw * scale_factor) // 2 * 2  # Force even
        scaled_h = CANVAS_H
        pan_range = max(0, scaled_w - CANVAS_W)
        if pan_range < 10:
            return _build_pushin_filter(frames, zoom_extra)
        vf = (
            f"scale={scaled_w}:{scaled_h},"
            f"crop=w={CANVAS_W}:h={CANVAS_H}:"
            f"x='trunc({pan_range}*(1-n/{frames}))':"
            f"y=0,"
            f"scale={OUT_W}:{OUT_H}"
        )
        return vf

    elif strategy == "vpan_reverse":
        # Vertical pan bottom to top
        scale_factor = CANVAS_W / pw
        scaled_w = CANVAS_W
        scaled_h = int(ph * scale_factor) // 2 * 2  # Force even
        pan_range = max(0, scaled_h - CANVAS_H)
        if pan_range < 10:
            return _build_pushin_filter(frames, zoom_extra)
        vf = (
            f"scale={scaled_w}:{scaled_h},"
            f"crop=w={CANVAS_W}:h={CANVAS_H}:"
            f"x=0:"
            f"y='trunc({pan_range}*(1-n/{frames}))',"
            f"scale={OUT_W}:{OUT_H}"
        )
        return vf

    elif strategy == "push_in":
        return _build_pushin_filter(frames, zoom_extra)

    elif strategy == "pull_back":
        return _build_pullback_filter(frames, zoom_extra)

    else:
        return _build_pushin_filter(frames, zoom_extra)


def _build_pushin_filter(frames: int, extra: float = 0.0) -> str:
    """Standard 4K pre-scaled centered push-in via zoompan."""
    z_start = 1.0 + extra
    z_end = z_start + 0.16
    return (
        f"scale={CANVAS_W}:{CANVAS_H},"
        f"zoompan=z='{z_start}+{z_end - z_start:.3f}*(on/{frames})':"
        f"x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
        f"d={frames}:s={OUT_W}x{OUT_H}:fps={FPS}"
    )


def _build_pullback_filter(frames: int, extra: float = 0.0) -> str:
    """4K pre-scaled centered pull-back via zoompan."""
    z_start = 1.18 + extra
    z_end = 1.05
    return (
        f"scale={CANVAS_W}:{CANVAS_H},"
        f"zoompan=z='{z_start}-{z_start - z_end:.3f}*(on/{frames})':"
        f"x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
        f"d={frames}:s={OUT_W}x{OUT_H}:fps={FPS}"
    )


def generate_traversal_clip(
    panel_path: str | Path,
    duration: float,
    output_path: str | Path,
    ffmpeg_exe: str,
    motion_type: str | None = None,
    zoom_extra: float = 0.0,
) -> Path:
    """
    Generate a single camera motion clip from a panel image.
    The camera fills the frame with artwork and traverses the full content.
    """
    panel_info = classify_panel(panel_path)
    vf = build_traversal_filter(panel_info, duration, motion_type, zoom_extra)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-loop", "1",
        "-framerate", str(FPS),
        "-i", str(Path(panel_path).resolve().as_posix()),
        "-vf", vf,
        "-t", f"{duration:.2f}",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        str(output_path.resolve().as_posix()),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Traversal clip failed: {res.stderr[-500:]}")
    return output_path


# ─── DOCTOR DOOM vs THANOS — Full-Content Traversal Map ─────────
# Each shot uses the FULL panel region to preserve ALL content.
# Camera movements traverse the artwork so the viewer sees everything.

DOOM_TRAVERSAL_BEATS = [
    {
        # Shot 1 — HOOK: God Emperor Doom with army
        # FULL top panel from panel_1.jpg — wide battle scene
        # Camera: Horizontal pan left→right reveals Doom, army, creatures
        "source": "temp/doom_panels/panel_1.jpg",
        "roi": (0, 0, 728, 490),
        "motion": "hpan",
        "dur": 5.60,
        "name": "Hook: God Emperor Doom with army (full pan)",
    },
    {
        # Shot 2 — CONTEXT: Thanos arrives — ENOUGH! confrontation
        # Bottom half of panel_1 — includes ALL panels (ENOUGH, landing, DOOM, dialogue)
        "source": "temp/doom_panels/panel_1.jpg",
        "roi": (0, 460, 728, 1119),
        "motion": "hpan",
        "dur": 9.90,
        "name": "Context: Thanos arrives — full confrontation (pan)",
    },
    {
        # Shot 3 — DIALOGUE: Thanos close-up ("weak god, pretender", "bow before me")
        # Top of panel_full_page — Thanos's menacing face + dialogue bubbles
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 0, 728, 400),
        "motion": "push_in",
        "dur": 10.50,
        "name": "Dialogue: Thanos — weak god, pretender (push-in)",
    },
    {
        # Shot 4 — STANDOFF: Doom vs Thanos dialogue
        # Middle panels — Doom asks "Infinity Gauntlet?" + Thanos "I remain Thanos"
        # FULL width showing BOTH characters and ALL dialogue bubbles
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 350, 728, 680),
        "motion": "hpan",
        "dur": 7.10,
        "name": "Standoff: Doom vs Thanos — full dialogue (pan)",
    },
    {
        # Shot 5 — CONFLICT: Thanos's arrogant smirk
        # Same region but reverse pan (Thanos → Doom) for variety
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 350, 728, 680),
        "motion": "hpan_reverse",
        "dur": 7.40,
        "name": "Conflict: Thanos smirks — reverse pan",
    },
    {
        # Shot 6 — ACTION: Doom strikes — HURK!
        # Full HURK action panel — Doom punches into Thanos's chest
        # Expanded ROI to include full composition (both characters + HURK! bubble)
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 650, 728, 970),
        "motion": "hpan",
        "dur": 7.30,
        "name": "Action: Doom strikes HURK! — full action (pan)",
    },
    {
        # Shot 7 — CLIMAX: Doom rips spine
        # Full splash — skull, Doom, debris, "That appears... untrue"
        "source": "temp/doom_panels/panel_full_page.jpg",
        "roi": (0, 920, 728, 1629),
        "motion": "push_in",
        "dur": 11.46,
        "name": "Climax: Spine rip — full splash (push-in)",
    },
]


def extract_and_render_traversal_shots(
    beats: list[dict],
    output_dir: str | Path,
    ffmpeg_exe: str,
) -> list[Path]:
    """
    Extract ROI panels and render camera traversal clips for each beat.
    Returns list of output clip paths.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    clips = []

    # Temp dir for extracted panels
    panels_dir = output_dir / "extracted_panels"
    panels_dir.mkdir(exist_ok=True)

    from panel_extractor import crop_roi_fullframe, _cover_crop_to_target

    for i, beat in enumerate(beats):
        # 1. Extract the ROI region (keep original aspect ratio, don't force 9:16)
        img = Image.open(beat["source"]).convert("RGB")
        x1, y1, x2, y2 = beat["roi"]
        region = img.crop((x1, y1, x2, y2))

        # Save the raw extracted panel (native aspect ratio)
        panel_path = panels_dir / f"panel_{i+1:02d}.jpg"
        region.save(str(panel_path), quality=95)

        # 2. Classify and render traversal clip
        clip_path = output_dir / f"shot_{i+1:02d}.mp4"
        generate_traversal_clip(
            panel_path=panel_path,
            duration=beat["dur"],
            output_path=clip_path,
            ffmpeg_exe=ffmpeg_exe,
            motion_type=beat.get("motion"),
        )

        name = beat.get("name", f"Shot {i+1}")
        info = classify_panel(panel_path)
        actual_motion = beat.get("motion") or info["strategy"]
        print(f"   🎥 Shot {i+1} ({beat['dur']:.1f}s): {name}")
        print(f"      Panel {info['width']}×{info['height']} (ratio {info['ratio']:.2f}) → {actual_motion} → {clip_path.name}")

        clips.append(clip_path)

    return clips


# ─── CLI test ────────────────────────────────────────────────────

if __name__ == "__main__":
    import imageio_ffmpeg
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    print("=" * 60)
    print("TESTING CINEMATIC TRAVERSAL — Doctor Doom vs Thanos")
    print("=" * 60)

    clips = extract_and_render_traversal_shots(
        DOOM_TRAVERSAL_BEATS,
        "temp/doom_traversal_test",
        ffmpeg_exe,
    )
    print(f"\n✅ Rendered {len(clips)} traversal clips")


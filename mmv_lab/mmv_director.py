"""
Experimental MMV Director v4 — Music-First Beat-Synced Manga Elevation Engine

Workflow:
1. Analyze & select the best MC elevation song first (here: Song 4 — 39.43s, 93.8 BPM,
   hero mission dialogue 0-5.5s -> rising choir 5.5-21.6s -> soaring MC peak 21.6-34.4s ->
   haunting finale & 38.65s sub-boom).
2. Map every panel cut, camera elevation, split-screen face-off, and eye/clash flare
   directly onto the verified audio onset peaks.
3. Zero robotic TTS over the song + zero-lag beat-locked kinetic typography.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from mmv_lab.audio_engine import build_final_mmv_audio
from mmv_lab.effects import (
    FPS,
    OUT_H,
    OUT_W,
    build_25d_layers,
    build_acknowledge_card,
    build_intro_title_card,
    build_popup_word_card,
    build_watermark_badge,
    composite_rgba_onto_bgr,
    render_25d_camera_frame,
    render_split_faceoff_frame,
    stylize_manga_source,
)

DEFAULT_SONG4_PATH = Path(
    r"C:\Users\nagis\.gemini\antigravity\brain\51b132ae-1c9e-4865-89e8-864dc6b3badc\.user_uploaded\media_1796212787076_96f7a6ea.mpeg"
)


def song4_mc_elevation_preset() -> dict:
    """
    26-beat choreography (39.43s) locked to Song 4's exact energy & peak timestamps:
    - 0.00-5.50s: Hero mission dialogue + world threat (peaks @ 0.80, 2.45, 4.55, 5.50)
    - 5.50-21.60s: Ethereal choir tension -> Zora & Secre stand -> arm shatters
    - 21.60-34.40s: SOARING MC ELEVATION PEAK -> rapid facial & split-screen cuts
    - 34.40-39.43s: Blackout drop-off -> Lucifero crimson gaze -> 38.65s final boom
    """
    shots = [
        # ── 0.00s - 5.50s : HERO MISSION DIALOGUE & THREAT ────────────────
        {   # 1 (0.00 - 0.80): Lucifero extreme crimson eye close-up
            "file": "page_004.png",
            "roi": (395, 110, 725, 445),
            "dur": 0.80,
            "motion": "whip_zoom_in",
            "tint": "lucifero_crimson",
            "glow_bgr": (65, 75, 255),
            "glow_strength": 0.45,
            "ember_bgr": (70, 85, 255),
            "shake": 0.0,
            "tilt": 0.6,
            "pitch": -4.0,
            "yaw": 2.0,
            "invert": False,
            "flash": False,
            "chroma": False,
            "ghost": True,
            "beat_pulse": False,
            "flares": [
                {"xy": (552, 224), "color_bgr": (55, 65, 255), "radius": 32, "streak": 165, "kind": "eye", "strength": 1.35},
                {"xy": (608, 232), "color_bgr": (55, 65, 255), "radius": 24, "streak": 120, "kind": "eye", "strength": 1.15},
            ],
        },
        {   # 2 (0.80 - 2.45): Demonic entity silhouette (hit @ 0.80s)
            "file": "page_001.png",
            "roi": (55, 20, 655, 975),
            "dur": 1.65,
            "motion": "whip_zoom_out",
            "tint": "warm_dark",
            "glow_bgr": (75, 190, 255),
            "glow_strength": 0.42,
            "ember_bgr": (80, 180, 255),
            "shake": 16.0,
            "tilt": -1.2,
            "pitch": -5.5,
            "yaw": -2.5,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (345, 210), "color_bgr": (85, 210, 255), "radius": 48, "streak": 200, "kind": "core", "strength": 0.85},
            ],
        },
        {   # 3 (2.45 - 4.55): Giant Black Bull charging (hit @ 2.45s)
            "file": "page_002.png",
            "roi": (60, 110, 2660, 1970),
            "dur": 2.10,
            "motion": "whip_pan_lr",
            "tint": "vivid_slate",
            "glow_bgr": (90, 200, 255),
            "glow_strength": 0.40,
            "ember_bgr": (90, 190, 255),
            "shake": 14.0,
            "tilt": 1.2,
            "pitch": 2.5,
            "yaw": -3.5,
            "invert": False,
            "flash": False,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (1760, 480), "color_bgr": (110, 215, 255), "radius": 60, "streak": 240, "kind": "eye", "strength": 0.90},
            ],
        },
        {   # 4 (4.55 - 5.50): Gravity shockwave eruption (hit @ 4.55s)
            "file": "page_003.png",
            "roi": (20, 20, 700, 680),
            "dur": 0.95,
            "motion": "whip_zoom_out",
            "tint": "cyan_dark",
            "glow_bgr": (255, 215, 90),
            "glow_strength": 0.50,
            "ember_bgr": (255, 205, 95),
            "shake": 18.0,
            "tilt": -1.5,
            "pitch": 0.0,
            "yaw": 0.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (356, 330), "color_bgr": (255, 225, 110), "radius": 52, "streak": 230, "kind": "core", "strength": 1.05},
            ],
        },

        # ── 5.50s - 15.95s : CHOIR TENSION & COUNTER TRAP STAND ───────────
        {   # 5 (5.50 - 8.60): Lucifero enters battlefield supreme (slow Aizen-style voiceover)
            "file": "page_004.png",
            "roi": (210, 30, 900, 840),
            "dur": 3.10,
            "motion": "whip_zoom_in",
            "tint": "lucifero_crimson",
            "glow_bgr": (70, 85, 255),
            "glow_strength": 0.52,
            "ember_bgr": (75, 95, 255),
            "shake": 22.0,
            "tilt": -1.4,
            "pitch": -6.0,
            "yaw": -3.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (552, 224), "color_bgr": (65, 85, 255), "radius": 38, "streak": 200, "kind": "eye", "strength": 1.35},
                {"xy": (608, 232), "color_bgr": (65, 85, 255), "radius": 32, "streak": 175, "kind": "eye", "strength": 1.20},
            ],
        },
        {   # 6 (8.60 - 9.85): Zora & Secre stepping into the storm
            "file": "page_005.png",
            "roi": (360, 80, 910, 720),
            "dur": 1.25,
            "motion": "whip_pan_rl",
            "tint": "violet_trap",
            "glow_bgr": (255, 130, 225),
            "glow_strength": 0.50,
            "ember_bgr": (245, 115, 235),
            "shake": 10.0,
            "tilt": 1.4,
            "pitch": 2.5,
            "yaw": 3.5,
            "invert": False,
            "flash": False,
            "chroma": False,
            "ghost": True,
            "beat_pulse": False,
            "flares": [
                {"xy": (488, 286), "color_bgr": (255, 135, 235), "radius": 30, "streak": 140, "kind": "eye", "strength": 0.95},
                {"xy": (652, 290), "color_bgr": (255, 165, 240), "radius": 24, "streak": 110, "kind": "eye", "strength": 0.85},
            ],
        },
        {   # 7 (9.85 - 11.45): Counter Trap × Sealing Magic Activation
            "file": "page_005.png",
            "roi": (40, 20, 910, 790),
            "dur": 1.60,
            "motion": "whip_pan_lr",
            "tint": "violet_trap",
            "glow_bgr": (255, 140, 235),
            "glow_strength": 0.60,
            "ember_bgr": (255, 140, 240),
            "shake": 16.0,
            "tilt": -1.5,
            "pitch": 2.0,
            "yaw": -3.5,
            "invert": False,
            "flash": False,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (512, 368), "color_bgr": (255, 160, 245), "radius": 66, "streak": 260, "kind": "core", "strength": 1.15},
            ],
        },
        {   # 8 (11.45 - 13.75): Fist-to-Fist Clash (choir @ 11.45s)
            "file": "page_006.png",
            "roi": (85, 50, 625, 585),
            "dur": 2.30,
            "motion": "punch_zoom",
            "tint": "violet_trap",
            "glow_bgr": (255, 155, 245),
            "glow_strength": 0.58,
            "ember_bgr": (255, 145, 240),
            "shake": 20.0,
            "tilt": 1.6,
            "pitch": -3.0,
            "yaw": 0.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": True,
            "beat_pulse": False,
            "flares": [
                {"xy": (374, 272), "color_bgr": (255, 185, 250), "radius": 58, "streak": 265, "kind": "core", "strength": 1.25},
            ],
        },
        {   # 9 (13.75 - 15.95): Wide clash spread — Lucifero vs Zora full-body standoff
            "file": "page_007.png",
            "roi": (35, 210, 1085, 960),
            "dur": 2.20,
            "motion": "whip_pan_rl",
            "tint": "violet_trap",
            "glow_bgr": (255, 150, 240),
            "glow_strength": 0.56,
            "ember_bgr": (255, 145, 240),
            "shake": 22.0,
            "tilt": -1.8,
            "pitch": 2.5,
            "yaw": -3.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": True,
            "beat_pulse": False,
            "flares": [
                {"xy": (575, 495), "color_bgr": (255, 185, 250), "radius": 62, "streak": 265, "kind": "core", "strength": 1.25},
                {"xy": (440, 360), "color_bgr": (70, 90, 255), "radius": 28, "streak": 130, "kind": "eye", "strength": 1.05},
            ],
        },

        # ── 15.95s - 21.60s : RISING SUSPENSE INTO MC ELEVATION PEAK ──────
        {   # 10 (15.95 - 18.40): Zora FULL face zoom OUT + animated hair wind motion!
            "file": "page_006.png",
            "roi": (355, 160, 685, 535),
            "dur": 2.45,
            "motion": "whip_zoom_out",
            "tint": "violet_trap",
            "glow_bgr": (255, 145, 240),
            "glow_strength": 0.50,
            "ember_bgr": (255, 145, 240),
            "shake": 14.0,
            "tilt": 1.5,
            "pitch": -2.5,
            "yaw": 3.0,
            "invert": False,
            "flash": False,
            "chroma": False,
            "ghost": True,
            "beat_pulse": False,
            "wind_rect": (435, 145, 710, 365),
            "flares": [
                {"xy": (488, 355), "color_bgr": (255, 155, 245), "radius": 32, "streak": 165, "kind": "eye", "strength": 1.15},
            ],
        },
        {   # 11 (18.40 - 20.40): SPLIT-SCREEN FACE-OFF (Lucifero crimson vs Zora FULL face)
            "type": "split",
            "split_mode": "horizontal",
            "dur": 2.00,
            "file_a": "page_004.png",
            "tint_a": "lucifero_crimson",
            "roi_a": (350, 120, 740, 440),
            "flares_a": [
                {"xy": (552, 224), "color_bgr": (65, 80, 255), "radius": 34, "streak": 175, "kind": "eye", "strength": 1.30},
                {"xy": (608, 232), "color_bgr": (65, 80, 255), "radius": 28, "streak": 145, "kind": "eye", "strength": 1.15},
            ],
            "file_b": "page_006.png",
            "tint_b": "violet_trap",
            "roi_b": (375, 200, 660, 445),
            "flares_b": [
                {"xy": (488, 355), "color_bgr": (255, 145, 245), "radius": 32, "streak": 165, "kind": "eye", "strength": 1.25},
            ],
            "ember_bgr": (255, 140, 240),
            "shake": 18.0,
        },
        {   # 12 (20.40 - 21.60): Tight collision core rushing into 21.60s peak!
            "file": "page_006.png",
            "roi": (180, 120, 540, 460),
            "dur": 1.20,
            "motion": "punch_zoom",
            "tint": "violet_trap",
            "glow_bgr": (255, 180, 250),
            "glow_strength": 0.65,
            "ember_bgr": (255, 170, 250),
            "shake": 16.0,
            "tilt": -2.0,
            "pitch": 0.0,
            "yaw": 0.0,
            "invert": False,
            "flash": False,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (374, 272), "color_bgr": (255, 200, 255), "radius": 62, "streak": 290, "kind": "core", "strength": 1.35},
            ],
        },

        # ── 21.60s - 34.40s : PEAK MC ELEVATION CHOIR CLIMAX! ─────────────
        {   # 13 (21.60 - 23.20): PEAK ERUPTS @ 21.60s — Counter Trap full shockwave
            "file": "page_005.png",
            "roi": (15, 15, 930, 800),
            "dur": 1.60,
            "motion": "whip_zoom_out",
            "tint": "violet_trap",
            "glow_bgr": (255, 155, 245),
            "glow_strength": 0.72,
            "ember_bgr": (255, 150, 245),
            "shake": 30.0,
            "tilt": 2.4,
            "pitch": -3.5,
            "yaw": 3.5,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": True,
            "flares": [
                {"xy": (512, 368), "color_bgr": (255, 185, 255), "radius": 72, "streak": 320, "kind": "core", "strength": 1.40},
            ],
        },
        {   # 14 (23.20 - 24.75): Full clash energy burst
            "file": "page_006.png",
            "roi": (60, 40, 650, 610),
            "dur": 1.55,
            "motion": "whip_pan_lr",
            "tint": "violet_trap",
            "glow_bgr": (255, 165, 245),
            "glow_strength": 0.65,
            "ember_bgr": (255, 160, 245),
            "shake": 22.0,
            "tilt": -2.0,
            "pitch": 2.5,
            "yaw": -3.0,
            "invert": False,
            "flash": False,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (374, 272), "color_bgr": (255, 195, 255), "radius": 62, "streak": 280, "kind": "core", "strength": 1.30},
            ],
        },
        {   # 15 (24.75 - 25.60): Lucifero left punch (hit @ 24.75s)
            "file": "page_006.png",
            "roi": (0, 50, 415, 580),
            "dur": 0.85,
            "motion": "whip_zoom_in",
            "tint": "lucifero_crimson",
            "glow_bgr": (75, 95, 255),
            "glow_strength": 0.58,
            "ember_bgr": (75, 95, 255),
            "shake": 22.0,
            "tilt": 2.5,
            "pitch": -4.0,
            "yaw": 4.0,
            "invert": True,
            "flash": False,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (278, 178), "color_bgr": (65, 85, 255), "radius": 34, "streak": 165, "kind": "eye", "strength": 1.25},
            ],
        },
        {   # 16 (25.60 - 26.25): Zora right block — zoom OUT (hit @ 25.60s)
            "file": "page_006.png",
            "roi": (260, 90, 712, 620),
            "dur": 0.65,
            "motion": "whip_zoom_out",
            "tint": "violet_trap",
            "glow_bgr": (255, 145, 240),
            "glow_strength": 0.60,
            "ember_bgr": (255, 145, 240),
            "shake": 22.0,
            "tilt": -2.5,
            "pitch": 3.5,
            "yaw": -4.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (488, 355), "color_bgr": (255, 155, 245), "radius": 32, "streak": 165, "kind": "eye", "strength": 1.25},
            ],
        },
        {   # 17 (26.25 - 27.90): Nacht & Yami arriving! (hit @ 26.25s)
            "file": "page_008.jpg",
            "roi": (440, 0, 1045, 360),
            "dur": 1.65,
            "motion": "whip_pan_lr",
            "tint": "warm_dark",
            "glow_bgr": (80, 130, 255),
            "glow_strength": 0.50,
            "ember_bgr": (80, 150, 255),
            "shake": 20.0,
            "tilt": 1.8,
            "pitch": -3.5,
            "yaw": 3.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": True,
            "flares": [
                {"xy": (608, 112), "color_bgr": (255, 150, 240), "radius": 26, "streak": 135, "kind": "eye", "strength": 1.15},
                {"xy": (850, 142), "color_bgr": (75, 110, 255), "radius": 28, "streak": 145, "kind": "eye", "strength": 1.15},
            ],
        },
        {   # 18 (27.90 - 29.25): Yami smirk close-up (hit @ 27.90s)
            "file": "page_008.jpg",
            "roi": (665, 0, 1045, 360),
            "dur": 1.35,
            "motion": "whip_zoom_in",
            "tint": "warm_dark",
            "glow_bgr": (80, 130, 255),
            "glow_strength": 0.48,
            "ember_bgr": (80, 130, 255),
            "shake": 22.0,
            "tilt": 2.2,
            "pitch": -4.0,
            "yaw": -4.0,
            "invert": False,
            "flash": False,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (850, 142), "color_bgr": (75, 110, 255), "radius": 28, "streak": 145, "kind": "eye", "strength": 1.15},
                {"xy": (898, 145), "color_bgr": (75, 110, 255), "radius": 26, "streak": 135, "kind": "eye", "strength": 1.10},
            ],
        },
        {   # 19 (29.25 - 29.90): Yuno Spirit Dive close-up (hit @ 29.25s)
            "file": "page_008.jpg",
            "roi": (425, 365, 755, 745),
            "dur": 0.65,
            "motion": "punch_zoom",
            "tint": "warm_dark",
            "glow_bgr": (120, 255, 140),
            "glow_strength": 0.50,
            "ember_bgr": (120, 255, 140),
            "shake": 22.0,
            "tilt": -2.0,
            "pitch": -3.0,
            "yaw": 3.0,
            "invert": True,
            "flash": False,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (568, 496), "color_bgr": (110, 255, 130), "radius": 26, "streak": 140, "kind": "eye", "strength": 1.15},
                {"xy": (600, 496), "color_bgr": (110, 255, 130), "radius": 24, "streak": 130, "kind": "eye", "strength": 1.10},
            ],
        },
        {   # 20 (29.90 - 30.50): Asta fierce grin close-up (hit @ 29.90s)
            "file": "page_008.jpg",
            "roi": (695, 375, 1045, 755),
            "dur": 0.60,
            "motion": "punch_zoom",
            "tint": "warm_dark",
            "glow_bgr": (90, 225, 255),
            "glow_strength": 0.55,
            "ember_bgr": (90, 225, 255),
            "shake": 24.0,
            "tilt": 2.4,
            "pitch": -3.5,
            "yaw": -3.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "flares": [
                {"xy": (818, 524), "color_bgr": (90, 225, 255), "radius": 28, "streak": 150, "kind": "eye", "strength": 1.15},
                {"xy": (882, 536), "color_bgr": (90, 225, 255), "radius": 30, "streak": 160, "kind": "eye", "strength": 1.20},
            ],
        },
        {   # 21 (30.50 - 31.40): SPLIT-SCREEN HERO FACE-OFF (Yami vs Asta, hit @ 30.50s)
            "type": "split",
            "split_mode": "horizontal",
            "dur": 0.90,
            "file_a": "page_008.jpg",
            "tint_a": "warm_dark",
            "roi_a": (685, 25, 1040, 320),
            "flares_a": [
                {"xy": (850, 142), "color_bgr": (75, 110, 255), "radius": 28, "streak": 150, "kind": "eye", "strength": 1.15},
                {"xy": (898, 145), "color_bgr": (75, 110, 255), "radius": 26, "streak": 140, "kind": "eye", "strength": 1.10},
            ],
            "file_b": "page_008.jpg",
            "tint_b": "warm_dark",
            "roi_b": (710, 385, 1045, 745),
            "flares_b": [
                {"xy": (818, 524), "color_bgr": (90, 225, 255), "radius": 28, "streak": 150, "kind": "eye", "strength": 1.15},
                {"xy": (882, 536), "color_bgr": (90, 225, 255), "radius": 30, "streak": 160, "kind": "eye", "strength": 1.20},
            ],
            "ember_bgr": (90, 200, 255),
            "shake": 24.0,
        },
        {   # 22 (31.40 - 32.25): Zora FULL face zoom OUT + hair wind (hit @ 31.40s)
            "file": "page_006.png",
            "roi": (355, 160, 685, 535),
            "dur": 0.85,
            "motion": "whip_zoom_out",
            "tint": "violet_trap",
            "glow_bgr": (255, 150, 240),
            "glow_strength": 0.55,
            "ember_bgr": (255, 145, 240),
            "shake": 22.0,
            "tilt": -2.4,
            "pitch": -3.0,
            "yaw": 3.5,
            "invert": True,
            "flash": False,
            "chroma": True,
            "ghost": True,
            "beat_pulse": True,
            "wind_rect": (435, 145, 710, 365),
            "flares": [
                {"xy": (488, 355), "color_bgr": (255, 155, 245), "radius": 32, "streak": 165, "kind": "eye", "strength": 1.25},
            ],
        },
        {   # 23 (32.25 - 34.40): Full Final Battle Colored Spread (hit @ 32.25s)
            "file": "page_008.jpg",
            "roi": (15, 15, 1030, 750),
            "dur": 2.15,
            "motion": "whip_pan_lr",
            "tint": "warm_dark",
            "glow_bgr": (75, 210, 255),
            "glow_strength": 0.55,
            "ember_bgr": (80, 200, 255),
            "shake": 22.0,
            "tilt": 1.5,
            "pitch": 0.0,
            "yaw": 2.5,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": True,
            "flares": [
                {"xy": (288, 146), "color_bgr": (70, 90, 255), "radius": 28, "streak": 150, "kind": "eye", "strength": 1.15},
                {"xy": (882, 536), "color_bgr": (90, 230, 255), "radius": 28, "streak": 150, "kind": "eye", "strength": 1.05},
            ],
        },

        # ── 34.40s - 39.43s : HAUNTING DROP-OFF & 38.65s FINAL BOOM ───────
        {   # 24 (34.40 - 34.85): Crisp 0.45s blackout beat-reset (hit @ 34.40s)
            "type": "blackout",
            "dur": 0.45,
        },
        {   # 25 (34.85 - 38.65): Lucifero crimson-eyed menacing stare (choir sustain)
            "file": "page_004.png",
            "roi": (375, 105, 755, 480),
            "dur": 3.80,
            "motion": "whip_zoom_in",
            "tint": "lucifero_crimson",
            "glow_bgr": (60, 70, 255),
            "glow_strength": 0.50,
            "ember_bgr": (65, 80, 255),
            "shake": 14.0,
            "tilt": 0.0,
            "pitch": -5.0,
            "yaw": 0.0,
            "invert": False,
            "flash": True,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (552, 224), "color_bgr": (55, 65, 255), "radius": 34, "streak": 195, "kind": "eye", "strength": 1.45},
                {"xy": (608, 232), "color_bgr": (55, 65, 255), "radius": 28, "streak": 160, "kind": "eye", "strength": 1.30},
            ],
        },
        {   # 26 (38.65 - 39.43): FINAL SUB-BASS BOOM @ 38.65s — Counter Trap punch impact flash!
            "file": "page_006.png",
            "roi": (150, 95, 575, 505),
            "dur": 0.78,
            "motion": "punch_zoom",
            "tint": "violet_trap",
            "glow_bgr": (255, 185, 255),
            "glow_strength": 0.75,
            "ember_bgr": (255, 180, 255),
            "shake": 30.0,
            "tilt": 0.0,
            "pitch": 0.0,
            "yaw": 0.0,
            "invert": True,
            "flash": False,
            "chroma": True,
            "ghost": False,
            "beat_pulse": False,
            "flares": [
                {"xy": (374, 272), "color_bgr": (255, 210, 255), "radius": 72, "streak": 340, "kind": "core", "strength": 1.50},
            ],
        },
    ]

    # Two slow, deep Aizen-style voice cues synced 1:1 to WordBoundaries
    # Music gently ducks to 0.62x during speech so slow voiceover stays clear
    voice_cues = [
        {
            "text": "All of your heads... are too high.",
            "start_sec": 5.50,    # Right as Lucifero enters the battlefield (Shot 5: 5.50-8.60s)
            "voice": "en-US-ChristopherNeural",
            "pitch": "-22Hz",
            "rate": "-26%",
            "gain": 0.55,
            "duck": 0.62,
            "hold_last_sec": 0.35,
            "word_map": {"YOUR": "UR"},
        },
        {
            "text": "I... acknowledge you... peasant.",
            "start_sec": 34.85,   # Closing Lucifero gaze (Shot 25: 34.85-38.65s)
            "voice": "en-US-ChristopherNeural",
            "pitch": "-23Hz",
            "rate": "-28%",
            "gain": 0.55,
            "duck": 0.62,
            "hold_last_sec": 0.65,
            "word_map": {"YOU": "U"},
        },
    ]

    return {
        "shots": shots,
        "pulse_bpm": 93.8,
        "intro": {
            "side": "DEFIANCE",
            "line1": "ZORA&SECRE",
            "line2": "COUNTER TRAP",
            "sub": "VS LUCIFERO",
            "start_sec": 0.80,   # Snaps on exact 0.80s hit!
            "end_sec": 3.20,
        },
        "voice_cues": voice_cues,
        "ack_text": None,
        "breakdown_start": 5.50,
        "drop_time": 21.60,
        "outro_start": 34.40,
        "popups": [],
    }


def auto_build_mmv_plan(panels_dir: Path, title: str = "MANGA EDIT") -> dict:
    """Generic beat-synced 2.5D MMV builder for arbitrary panel folders."""
    images = sorted(
        p for p in panels_dir.iterdir()
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    if not images:
        raise FileNotFoundError(f"No panels found in {panels_dir}")

    bbox_by_file: dict[str, list[tuple[int, int, int, int]]] = {}
    analysis_json = panels_dir / "pages_analysis.json"
    if analysis_json.exists():
        data = json.loads(analysis_json.read_text(encoding="utf-8"))
        for page in data:
            fname = page.get("page_file", "")
            rois = [tuple(p["bbox"]) for p in page.get("panels", []) if p.get("bbox")]
            if fname and rois:
                bbox_by_file[fname] = rois

    durations = [
        0.80, 1.65, 2.10, 0.95, 2.00, 1.80, 2.15, 2.30, 2.20,
        2.45, 2.00, 1.20, 1.60, 1.55, 0.85, 0.65, 1.65, 1.35,
        0.65, 0.60, 0.90, 0.85, 2.15, 1.10, 3.15, 0.78,
    ]
    motions = [
        "whip_zoom_in", "whip_zoom_out", "whip_pan_lr", "whip_zoom_out",
        "whip_zoom_in", "whip_pan_rl", "whip_pan_lr", "punch_zoom", "punch_zoom",
        "whip_zoom_in", "whip_zoom_in", "punch_zoom", "whip_zoom_out", "whip_pan_lr",
        "whip_zoom_in", "whip_zoom_in", "whip_pan_lr", "whip_zoom_in",
        "punch_zoom", "punch_zoom", "punch_zoom", "whip_zoom_in", "whip_pan_lr",
        "whip_zoom_in", "whip_zoom_in", "punch_zoom",
    ]
    tints = ["vivid_slate", "violet_trap", "lucifero_crimson", "cyan_dark"]

    shots = []
    for idx, (dur, mot) in enumerate(zip(durations, motions)):
        img_path = images[idx % len(images)]
        im = cv2.imread(str(img_path))
        ih, iw = im.shape[:2]
        rois = bbox_by_file.get(img_path.name) or [(0, 0, iw, ih)]
        roi = rois[idx % len(rois)]
        is_drop = 12 <= idx <= 22
        shots.append({
            "file": img_path.name,
            "roi": roi,
            "dur": dur,
            "motion": mot,
            "tint": tints[idx % len(tints)],
            "glow_bgr": (255, 145, 235) if idx % 2 else (80, 200, 255),
            "glow_strength": 0.55 if is_drop else 0.45,
            "ember_bgr": (255, 145, 235) if idx % 2 else (75, 110, 255),
            "shake": 22.0 if is_drop else 10.0,
            "tilt": (2.0 if idx % 2 == 0 else -2.0) if idx < len(durations) - 2 else 0.0,
            "pitch": (-4.5 if idx % 2 == 0 else 3.5),
            "yaw": (3.5 if idx % 3 == 0 else -3.5),
            "invert": is_drop and idx in (14, 18, 21),
            "flash": is_drop and idx in (12, 15, 16, 19, 22),
            "chroma": is_drop,
            "ghost": is_drop,
            "beat_pulse": is_drop,
            "flares": [],
        })

    words = title.upper().split()
    l1 = words[0] if words else "MANGA"
    l2 = " ".join(words[1:3]) if len(words) > 1 else "CLASH"
    return {
        "shots": shots,
        "pulse_bpm": 93.8,
        "intro": {
            "side": "MMV EDIT",
            "line1": l1,
            "line2": l2,
            "sub": "ELEVATION",
            "start_sec": 0.80,
            "end_sec": 3.20,
        },
        "voice_cues": [],
        "ack_text": None,
        "breakdown_start": 5.50,
        "drop_time": 21.60,
        "outro_start": 34.40,
        "popups": [{"word": l1, "start": 21.60, "end": 22.80}],
    }


def _downscale_if_huge(
    img: np.ndarray,
    max_dim: int = 1600,
) -> tuple[np.ndarray, float]:
    """Cap ultra-large scans (e.g. 2750x2048) to 1600px max side for 3x faster warping."""
    h, w = img.shape[:2]
    m = max(h, w)
    if m <= max_dim:
        return img, 1.0
    s = max_dim / float(m)
    resized = cv2.resize(img, (int(round(w * s)), int(round(h * s))), interpolation=cv2.INTER_AREA)
    return resized, s


def _scale_roi(roi: tuple[int, int, int, int], s: float) -> tuple[int, int, int, int]:
    if abs(s - 1.0) < 1e-4:
        return roi
    return tuple(int(round(v * s)) for v in roi)


def _scale_flares(flares: list[dict], s: float) -> list[dict]:
    if not flares or abs(s - 1.0) < 1e-4:
        return flares
    out = []
    for fl in flares:
        f = dict(fl)
        f["xy"] = (int(round(fl["xy"][0] * s)), int(round(fl["xy"][1] * s)))
        f["radius"] = max(8, int(round(fl.get("radius", 34) * s)))
        f["streak"] = max(16, int(round(fl.get("streak", 120) * s)))
        out.append(f)
    return out


def render_mmv_video(
    panels_dir: Path,
    output_mp4: Path,
    plan: dict,
    external_music: Path | None = None,
    watermark: str | None = "koushikedixxxx",
) -> Path:
    t0 = time.time()
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    work_dir = ROOT_DIR / "temp" / f"mmv_exp_{output_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    shots = plan["shots"]
    total_duration = round(sum(s["dur"] for s in shots), 3)
    pulse_bpm = float(plan.get("pulse_bpm", 93.8))

    cut_cues = []
    acc = 0.0
    for idx, s in enumerate(shots):
        if s.get("type") != "blackout":
            cut_cues.append(acc)
        acc += s["dur"]

    print(f"🔊 Building MMV stereo audio + synced bass voice ({total_duration:.2f}s, music={external_music.name if external_music else 'synth'})...")
    audio_aac = work_dir / "mmv_audio.aac"
    _, synced_popups = build_final_mmv_audio(
        output_aac=audio_aac,
        work_dir=work_dir,
        ffmpeg_exe=ffmpeg_exe,
        total_duration=total_duration,
        cut_cues=cut_cues,
        voice_cues=plan.get("voice_cues"),
        breakdown_start=plan.get("breakdown_start", 5.5),
        drop_time=plan.get("drop_time", 21.6),
        outro_start=plan.get("outro_start", 34.4),
        external_music=external_music,
    )
    all_popups = list(plan.get("popups", [])) + synced_popups
    if all_popups:
        print("   📝 Voice-synced word schedule:", [(p["word"], p["start"], p["end"]) for p in all_popups])

    print("🎨 Pre-grading & building 2.5D depth layers (vivid/violet/crimson)...")
    scale_by_file: dict[str, float] = {}
    graded_cache: dict[tuple, np.ndarray] = {}
    layer_cache: dict[tuple, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}

    def _ensure_panel(fname: str, tint: str, glow_bgr: tuple, glow_str: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        key = (fname, tint, glow_bgr, glow_str)
        if key not in layer_cache:
            raw = cv2.imread(str(panels_dir / fname))
            if raw is None:
                raise FileNotFoundError(f"Could not read panel: {panels_dir / fname}")
            raw_opt, sc = _downscale_if_huge(raw, max_dim=1600)
            scale_by_file[fname] = sc
            graded = stylize_manga_source(
                raw_opt,
                tint_mode=tint,
                glow_bgr=glow_bgr,
                glow_strength=glow_str,
                paper_ceiling=0.84,
            )
            graded_cache[key] = graded
            layer_cache[key] = build_25d_layers(graded)
        return layer_cache[key]

    for s in shots:
        stype = s.get("type", "single")
        if stype == "blackout":
            continue
        elif stype == "split":
            _ensure_panel(s["file_a"], s["tint_a"], (255, 140, 240), 0.45)
            _ensure_panel(s["file_b"], s["tint_b"], (255, 140, 240), 0.45)
        else:
            _ensure_panel(s["file"], s["tint"], s["glow_bgr"], s["glow_strength"])

    intro = plan["intro"]
    intro_rgba = build_intro_title_card(intro["side"], intro["line1"], intro["line2"], intro["sub"])
    popup_cards = [
        (p["start"], p["end"], build_popup_word_card(p["word"]))
        for p in all_popups
    ]
    ack_rgba = build_acknowledge_card(plan["ack_text"]) if plan.get("ack_text") else None
    badge_rgba = build_watermark_badge(watermark) if watermark else None

    raw_video = work_dir / "mmv_video_only.mp4"
    enc_log_path = work_dir / "ffmpeg_encode.log"
    enc_cmd = [
        ffmpeg_exe, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{OUT_W}x{OUT_H}",
        "-r", str(FPS),
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        str(raw_video.resolve().as_posix()),
    ]
    enc_log_f = open(enc_log_path, "wb")
    proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=enc_log_f)

    black_frame = np.zeros((OUT_H, OUT_W, 3), dtype=np.uint8)
    print(f"🎬 Rendering {len(shots)} MMV v4 shots ({int(round(total_duration * FPS))} frames @ {FPS}fps)...")
    global_frame = 0

    for idx, s in enumerate(shots):
        stype = s.get("type", "single")
        n_frames = max(1, int(round(s["dur"] * FPS)))
        dt_norm = 1.0 / max(1, n_frames)
        label = stype if stype != "single" else f"{s['motion']} <- {s['file']}"
        print(f"   ⚡ Shot {idx + 1}/{len(shots)} ({s['dur']:.2f}s, {label})")

        for f in range(n_frames):
            t_norm = f / max(1, n_frames - 1) if n_frames > 1 else 0.0
            t_sec_in_shot = f / FPS
            t_rem_in_shot = max(0.0, (n_frames - 1 - f) / FPS)
            t_global = global_frame / FPS

            if stype == "blackout":
                frame = black_frame.copy()
            elif stype == "split":
                pa = graded_cache[(s["file_a"], s["tint_a"], (255, 140, 240), 0.45)]
                pb = graded_cache[(s["file_b"], s["tint_b"], (255, 140, 240), 0.45)]
                sa = scale_by_file[s["file_a"]]
                sb = scale_by_file[s["file_b"]]
                frame = render_split_faceoff_frame(
                    panel_a=pa,
                    roi_a=_scale_roi(s["roi_a"], sa),
                    flares_a=_scale_flares(s.get("flares_a", []), sa),
                    panel_b=pb,
                    roi_b=_scale_roi(s["roi_b"], sb),
                    flares_b=_scale_flares(s.get("flares_b", []), sb),
                    t_norm=t_norm,
                    t_sec_in_shot=t_sec_in_shot,
                    t_global=t_global,
                    split_mode=s.get("split_mode", "horizontal"),
                    shake_amp=s.get("shake", 20.0),
                    ember_bgr=s.get("ember_bgr", (255, 140, 240)),
                    out_w=OUT_W,
                    out_h=OUT_H,
                )
            else:
                bg_bgr, fg_bgr, fg_alpha = layer_cache[(s["file"], s["tint"], s["glow_bgr"], s["glow_strength"])]
                sc = scale_by_file[s["file"]]
                frame = render_25d_camera_frame(
                    bg_bgr=bg_bgr,
                    fg_bgr=fg_bgr,
                    fg_alpha=fg_alpha,
                    roi=_scale_roi(s["roi"], sc),
                    t_norm=t_norm,
                    dt_norm=dt_norm,
                    t_sec_in_shot=t_sec_in_shot,
                    t_rem_in_shot=t_rem_in_shot,
                    t_global=t_global,
                    motion=s["motion"],
                    shake_amp=s["shake"],
                    tilt_deg=s["tilt"],
                    elev_pitch=s.get("pitch", 0.0),
                    elev_yaw=s.get("yaw", 0.0),
                    invert_impact=s["invert"],
                    flash_on_entry=s["flash"],
                    chromatic_hit=s["chroma"],
                    double_ghost=s.get("ghost", False),
                    beat_pulse=s.get("beat_pulse", False),
                    pulse_bpm=pulse_bpm,
                    flares=_scale_flares(s.get("flares", []), sc),
                    wind_rect=_scale_roi(s["wind_rect"], sc) if s.get("wind_rect") else None,
                    ember_bgr=s.get("ember_bgr", (230, 110, 255)),
                    out_w=OUT_W,
                    out_h=OUT_H,
                )

            # Zero-lag beat-locked typography (snaps instantaneously on beat peak!)
            intro_start = intro.get("start_sec", 0.0)
            if intro_start <= t_global <= intro["end_sec"]:
                frame = composite_rgba_onto_bgr(frame, intro_rgba, opacity=1.0)

            for p_start, p_end, p_rgba in popup_cards:
                if p_start <= t_global <= p_end:
                    # Snappy 2-frame punch settle (no slow fade lag!)
                    dt_pop = t_global - p_start
                    sc_pop = 1.14 if dt_pop < 0.07 else 1.0
                    frame = composite_rgba_onto_bgr(frame, p_rgba, opacity=1.0, scale=sc_pop)

            if ack_rgba is not None and plan.get("ack_start", 999) <= t_global <= plan.get("ack_end", 999):
                frame = composite_rgba_onto_bgr(frame, ack_rgba, opacity=1.0)

            if badge_rgba is not None and stype != "blackout":
                frame = composite_rgba_onto_bgr(frame, badge_rgba, opacity=0.65)

            if t_global > total_duration - 0.55:
                fade = max(0.0, (total_duration - t_global) / 0.55)
                frame = cv2.convertScaleAbs(frame, alpha=fade)

            proc.stdin.write(frame.tobytes())
            global_frame += 1

    proc.stdin.close()
    ret = proc.wait()
    enc_log_f.close()
    if ret != 0:
        stderr_out = enc_log_path.read_text(encoding="utf-8", errors="ignore")
        raise RuntimeError(f"FFmpeg raw encode failed: {stderr_out[-400:]}")

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    mux_cmd = [
        ffmpeg_exe, "-y",
        "-i", str(raw_video.resolve().as_posix()),
        "-i", str(audio_aac.resolve().as_posix()),
        "-c:v", "copy",
        "-c:a", "copy",
        "-shortest",
        str(output_mp4.resolve().as_posix()),
    ]
    res = subprocess.run(mux_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Audio mux failed: {res.stderr[-300:]}")

    size_mb = output_mp4.stat().st_size / (1024 * 1024)
    print(f"🎉 Experimental MMV v4 complete in {time.time() - t0:.2f}s -> {output_mp4} ({size_mb:.2f} MB)")
    return output_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimental MMV v4 Music-First Edit Director")
    parser.add_argument(
        "--panels",
        type=Path,
        default=ROOT_DIR / "comic_projects" / "Black_Clover_Zora_vs_Lucifero" / "panels",
        help="Path to panel images folder",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR / "output" / "EXP_Black_Clover_MMV_v4.mp4",
        help="Output MP4 path",
    )
    parser.add_argument(
        "--preset",
        choices=["song4_mc_elevation", "auto"],
        default="song4_mc_elevation",
        help="Choreography preset",
    )
    parser.add_argument("--title", type=str, default="ZORA VS LUCIFERO", help="Title for --preset auto")
    parser.add_argument(
        "--music",
        type=Path,
        default=DEFAULT_SONG4_PATH,
        help="External MP3/WAV/MPEG music track",
    )
    parser.add_argument("--tag", type=str, default="koushikedixxxx", help="Bottom tag text (empty to disable)")

    args = parser.parse_args()
    if args.preset == "song4_mc_elevation":
        plan = song4_mc_elevation_preset()
    else:
        plan = auto_build_mmv_plan(args.panels, title=args.title)

    render_mmv_video(
        panels_dir=args.panels,
        output_mp4=args.output,
        plan=plan,
        external_music=args.music,
        watermark=(args.tag or None),
    )


if __name__ == "__main__":
    main()

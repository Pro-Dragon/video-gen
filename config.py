"""
Configuration module for the Video Generator pipeline.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# ─── API Keys ───────────────────────────────────────────────
def _load_api_keys(prefix: str, placeholder: str) -> list[str]:
    """Collect unique, non-placeholder API keys from ENV, ENVS, and ENV_<N>."""
    raw: list[str] = []
    primary = os.getenv(prefix, "").strip()
    if primary:
        raw.append(primary)

    multi = os.getenv(f"{prefix}S", "")
    if multi:
        raw.extend(k.strip() for k in multi.split(",") if k.strip())

    numbered = []
    for k, v in os.environ.items():
        if k.startswith(f"{prefix}_") and k[len(prefix) + 1 :].isdigit():
            numbered.append((int(k[len(prefix) + 1 :]), v.strip()))
    for _, val in sorted(numbered):
        if val:
            raw.append(val)

    seen: set[str] = set()
    keys: list[str] = []
    for k in raw:
        if k and k != placeholder and k not in seen:
            seen.add(k)
            keys.append(k)
    return keys


GEMINI_API_KEYS = _load_api_keys("GEMINI_API_KEY", "your_gemini_api_key_here")
GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else os.getenv("GEMINI_API_KEY", "")

PIXABAY_API_KEYS = _load_api_keys("PIXABAY_API_KEY", "your_pixabay_api_key_here")
PIXABAY_API_KEY = PIXABAY_API_KEYS[0] if PIXABAY_API_KEYS else os.getenv("PIXABAY_API_KEY", "")

# ─── Directories ────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
FONTS_DIR = BASE_DIR / "fonts"

# Create dirs
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)
FONTS_DIR.mkdir(exist_ok=True)

# ─── Video Settings ─────────────────────────────────────────
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
FPS = 30
VIDEO_DURATION_TARGET = 60  # seconds (target)

# ─── Voice Settings ─────────────────────────────────────────
TTS_VOICE = "en-US-AndrewMultilingualNeural"  # Warm, fluent, conversational male narrator
TTS_RATE = "+28%"   # Energetic Shorts pacing (~210-220 WPM, keeps 170-195 words under 60s)

# ─── Subtitle Settings (ASS / Viral Shorts Style) ────────────
SUBTITLE_FONT_NAME = "Arial Black"
SUBTITLE_FONT_SIZE = 62
SUBTITLE_PRIMARY_COLOR = "&H00FFFFFF"  # Crisp White (&HAABBGGRR)
SUBTITLE_OUTLINE_COLOR = "&H00000000"  # Black outline
SUBTITLE_OUTLINE_WIDTH = 5
SUBTITLE_SHADOW_DEPTH = 2
SUBTITLE_MARGIN_V = 640  # Center-lower third (~66% down 1920px frame)
SUBTITLE_WORDS_PER_GROUP = 3  # Punchy 2-3 words per flash
SUBTITLE_UPPERCASE = False  # Natural mixed case like Comics Explained Shorts

# ─── Script Generation ──────────────────────────────────────
SCRIPT_PROMPT_TEMPLATE = """You are a fast-paced, conversational short-form video storyteller. Write a script for a 50-55 second YouTube Shorts / Instagram Reels video about: "{topic}"

RULES:
1. Start with a punchy, conversational hook in the first line (e.g., "Check this out...", "So at one point...", "This is one of the wildest stories...")
2. Keep the tone smooth, energetic, and natural — like explaining something crazy to a friend in one continuous flow
3. Use simple, spoken language without stiff narrator clichés or melodramatic pauses
4. End with a memorable payoff and a quick natural CTA (e.g., "Make sure you follow for more.")
5. Return ONLY the spoken narration text — no stage directions, no timestamps, no scene descriptions
6. Keep it between 170-195 words (at +22% speech rate, ~180 words hits ~52 seconds)

Return ONLY the narration script, nothing else. No titles, no labels, no formatting markers."""

# ─── Pixabay Search ──────────────────────────────────────────
# Leave blank to use gradient backgrounds (no API needed)
PIXABAY_VIDEOS_PER_SEARCH = 5


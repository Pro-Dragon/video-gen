"""
Configuration module for the Video Generator pipeline.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# ─── API Keys ───────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")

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
TTS_VOICE = "en-US-ChristopherNeural"  # Male dramatic voice
TTS_RATE = "+0%"   # Speed adjustment

# ─── Subtitle Settings (ASS / Viral Style) ───────────────────
SUBTITLE_FONT_NAME = "Arial Black"
SUBTITLE_FONT_SIZE = 70
SUBTITLE_PRIMARY_COLOR = "&H0000FFFF"  # Vibrant Yellow (&HAABBGGRR)
SUBTITLE_OUTLINE_COLOR = "&H00000000"  # Black outline
SUBTITLE_OUTLINE_WIDTH = 5
SUBTITLE_SHADOW_DEPTH = 2
SUBTITLE_MARGIN_V = 450  # Distance from bottom (lower third)
SUBTITLE_WORDS_PER_GROUP = 3  # Punchy 3 words per line

# ─── Script Generation ──────────────────────────────────────
SCRIPT_PROMPT_TEMPLATE = """You are a viral short-form video scriptwriter. Write a script for a 50-60 second YouTube Shorts / Instagram Reels video about: "{topic}"

RULES:
1. Start with a POWERFUL HOOK in the first line that makes people stop scrolling (e.g., "You won't believe...", "The strange story behind...", "Did you know that...")
2. Tell a fascinating, surprising story with twists
3. Use simple, conversational language
4. End with a mind-blowing fact or call to action
5. The script should be ONLY the narration text — no stage directions, no timestamps, no scene descriptions
6. Keep it between 120-160 words (perfect for 50-60 seconds of speech)
7. Make it emotionally engaging — curiosity, surprise, wonder

Return ONLY the narration script, nothing else. No titles, no labels, no formatting markers."""

# ─── Pixabay Search ──────────────────────────────────────────
# Leave blank to use gradient backgrounds (no API needed)
PIXABAY_VIDEOS_PER_SEARCH = 5


"""
🎬 Viral Shorts Video Generator
================================
Fully automated pipeline to create "Did You Know" / fact-based short-form videos.

Usage:
    python main.py "The Strange Story Behind Coffee"
    python main.py "Why do we dream?"
    python main.py "The dark history of chocolate"

Pipeline:
    1. Generate script using Gemini AI
    2. Convert script to voice narration using Edge TTS
    3. Download relevant stock footage from Pexels
    4. Generate animated subtitle overlays
    5. Compose final 9:16 vertical video
"""
import sys
import shutil
import time
from pathlib import Path

from config import TEMP_DIR, OUTPUT_DIR
from script_generator import generate_script, generate_search_terms
from voice_generator import generate_voice
from footage_downloader import fetch_footage
from video_composer import compose_final_video


def clean_temp():
    """Clean temporary files from previous runs."""
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR)
    TEMP_DIR.mkdir(exist_ok=True)


def generate_video(topic: str) -> Path:
    """
    Full pipeline: topic → finished video.
    Returns the path to the final video file.
    """
    start_time = time.time()

    print("=" * 60)
    print(f"🎬 VIRAL SHORTS GENERATOR")
    print(f"📌 Topic: {topic}")
    print("=" * 60)

    # Clean up temp from previous runs
    clean_temp()

    # ── Step 1: Generate Script ──────────────────────────────
    print("\n📝 Step 1/5: Generating script...")
    script = generate_script(topic)
    print(f"\n--- Script Preview ---\n{script[:200]}...\n")

    # Save script for reference
    script_path = TEMP_DIR / "script.txt"
    script_path.write_text(script, encoding="utf-8")

    # ── Step 2: Generate Voice ───────────────────────────────
    print("🎤 Step 2/5: Generating voiceover...")
    audio_path, subtitle_path = generate_voice(script)

    # ── Step 3: Download Footage ─────────────────────────────
    print("\n🎥 Step 3/5: Downloading stock footage...")
    search_terms = generate_search_terms(topic, script)
    footage_paths = fetch_footage(search_terms)

    # ── Step 4 & 5: Compose Video (subtitles + rendering) ───
    print("\n🎬 Step 4-5/5: Composing and rendering video...")

    # Create a safe filename from the topic
    safe_name = "".join(c if c.isalnum() or c in " -_" else "" for c in topic)
    safe_name = safe_name.strip().replace(" ", "_")[:50]
    output_filename = f"{safe_name}_{int(time.time())}"

    output_path = compose_final_video(
        audio_path=audio_path,
        subtitle_path=subtitle_path,
        footage_paths=footage_paths,
        output_filename=output_filename,
    )

    elapsed = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"🎉 VIDEO COMPLETE!")
    print(f"📁 Output: {output_path}")
    print(f"⏱️  Time: {elapsed:.1f}s")
    print("=" * 60)

    return output_path


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py \"Your Topic Here\"")
        print("\nExamples:")
        print('  python main.py "The Strange Story Behind Coffee"')
        print('  python main.py "Why Do Cats Purr?"')
        print('  python main.py "The Dark History of Chocolate"')
        print('  python main.py "How Did Humans Discover Fire?"')
        sys.exit(1)

    topic = " ".join(sys.argv[1:])
    generate_video(topic)


if __name__ == "__main__":
    main()


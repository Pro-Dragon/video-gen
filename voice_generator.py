"""
Voice Generator — Converts script text to speech using Edge TTS (100% free).
"""
import asyncio
import edge_tts
from pathlib import Path
from config import TEMP_DIR, TTS_VOICE, TTS_RATE


async def _generate_voice_async(text: str, output_path: Path, subtitle_path: Path):
    """Internal async function to generate voice + subtitle metadata."""
    communicate = edge_tts.Communicate(
        text,
        TTS_VOICE,
        rate=TTS_RATE,
        boundary="WordBoundary",
    )
    submaker = edge_tts.SubMaker()

    with open(output_path, "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)

    # Save subtitle data as SRT
    with open(subtitle_path, "w", encoding="utf-8") as f:
        f.write(submaker.get_srt())

    print(f"✅ Voice audio saved: {output_path}")
    print(f"✅ Subtitle data saved: {subtitle_path}")


def generate_voice(text: str, filename: str = "narration") -> tuple[Path, Path]:
    """
    Generate voice narration and subtitle timing data.
    Returns: (audio_path, subtitle_path)
    """
    audio_path = TEMP_DIR / f"{filename}.mp3"
    subtitle_path = TEMP_DIR / f"{filename}.srt"

    asyncio.run(_generate_voice_async(text, audio_path, subtitle_path))
    return audio_path, subtitle_path


if __name__ == "__main__":
    test_text = "Did you know that coffee was discovered by dancing goats in Ethiopia?"
    audio, subs = generate_voice(test_text)
    print(f"Audio: {audio}\nSubs: {subs}")

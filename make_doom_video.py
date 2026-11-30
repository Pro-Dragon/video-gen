"""
Marvel Comic Video Creator — Doctor Doom vs Thanos (Secret Wars #8)
"""
import asyncio
from pathlib import Path
import edge_tts
from moviepy import AudioFileClip
from video_composer import compose_final_video

SCRIPT = """In the entire history of Marvel Comics, this is the most terrifying Doctor Doom moment ever written.

During Secret Wars, Doctor Doom took the power of the Beyonders and became God Emperor Doom, ruling over Battleworld. But then... Thanos arrived.

Thanos looked straight into the eyes of a literal god and laughed. He told Doom: "You are a weak god. A pretender. It is YOU who should bow before ME."

Doom didn't flinch. He calmly looked at the Mad Titan and asked a simple question: "Do you have an Infinity Gauntlet now?"

Thanos smirked and said: "I do not. Yet I remain Thanos. And for you, that will be enough."

Big mistake. Without saying another word, God Emperor Doom stepped forward and punched straight into Thanos's chest.

In one effortless motion, Doom ripped Thanos's entire skeleton and spine straight out of his body. As the Mad Titan dissolved into dust, Doom coldly whispered: "That appears... untrue."
"""

DOOM_DIR = Path("temp/doom_project")
SCENES_DIR = Path("temp/doom_story_scenes")


async def generate_doom_audio():
    print("🎤 Generating dramatic voiceover with Edge TTS (+12% rate)...")
    comm = edge_tts.Communicate(
        SCRIPT,
        "en-US-ChristopherNeural",
        rate="+12%",
        boundary="WordBoundary",
    )
    submaker = edge_tts.SubMaker()

    audio_path = DOOM_DIR / "narration.mp3"
    srt_path = DOOM_DIR / "narration.srt"

    with open(audio_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)

    srt_path.write_text(submaker.get_srt(), encoding="utf-8")
    print(f"✅ Voice saved: {audio_path}")
    print(f"✅ Subtitles saved: {srt_path}")
    return audio_path, srt_path


def build_doom_video():
    audio_path, srt_path = asyncio.run(generate_doom_audio())
    scenes = sorted(SCENES_DIR.glob("scene_*.jpg"))
    print(f"🎬 Composing final video with {len(scenes)} comic scenes...")

    output_path = compose_final_video(
        audio_path=audio_path,
        subtitle_path=srt_path,
        footage_paths=scenes,
        output_filename="Doctor_Doom_Rips_Thanos_Spine",
    )
    print(f"\n🎉 SUCCESS! Marvel Comic Short created at:\n{output_path}")
    return output_path


if __name__ == "__main__":
    build_doom_video()

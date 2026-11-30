"""
Comic Video Director — Master Engine for Cinematic Comic Explanation Videos
Builds 9:16 vertical YouTube Shorts (1080x1920 @ 30 FPS) with:
1. Full-frame comic artwork filling every pixel (no blur padding) via directorial ROI crops.
2. Narrative-driven dynamic camera movements (slow push-ins, pans, punch-ins, vertical pans).
3. Dramatic Edge-TTS voiceover synchronized to narrative beats.
4. Cinematic sound design (dark tension drone + sub-bass action impacts).
5. Viral ASS subtitles (bold yellow text, 5px black outline, lower third).
6. Fallback: ambient Gaussian blur backdrop for panels that can't fill the frame.
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
import wave
from pathlib import Path
from PIL import Image, ImageFilter, ImageEnhance
import numpy as np
import edge_tts
import imageio_ffmpeg
from moviepy import AudioFileClip

from config import (
    BASE_DIR,
    TEMP_DIR,
    OUTPUT_DIR,
    VIDEO_WIDTH,
    VIDEO_HEIGHT,
    FPS,
    SUBTITLE_FONT_NAME,
    SUBTITLE_FONT_SIZE,
    SUBTITLE_PRIMARY_COLOR,
    SUBTITLE_OUTLINE_COLOR,
    SUBTITLE_OUTLINE_WIDTH,
    SUBTITLE_SHADOW_DEPTH,
    SUBTITLE_MARGIN_V,
    SUBTITLE_WORDS_PER_GROUP,
    GEMINI_API_KEY,
)

from panel_extractor import extract_directorial_scenes, DOOM_ROI_MAP
from cinematic_traversal import (
    extract_and_render_traversal_shots,
    DOOM_TRAVERSAL_BEATS,
)
from comic_analyzer import auto_analyze_comic

MASTER_SCRIPT_PROMPT = """You are an expert comic-book storyteller, cinematic video director, and professional short-form video editor for YouTube Shorts and Instagram Reels.

Story / Event: "{story}"
Featured Character: "{character}"

Write a high-retention narration script following these strict rules:
1. HOOK (0-5s): Start with a shocking opening line that immediately grabs attention (e.g. "In the entire history of Marvel Comics...", "This is the single most terrifying moment...").
2. CONTEXT (5-15s): Introduce the character's terrifying power, stakes, or the impossible setup.
3. DEVELOPMENT (15-30s): Build the standoff or confrontation with dramatic quotes or dialogue.
4. TURNING POINT (30-42s): The fatal arrogance, mistake, or challenge.
5. CLIMAX (42-52s): The brutal or epic peak payoff (godlike display or brutal defeat).
6. CONCLUSION (52-59s): A chilling, memorable final line or quote.

STRICT CONSTRAINTS:
- Script MUST be between 130 and 145 words (so at +12% speech speed it lasts 55-59 seconds).
- Return ONLY the spoken narration text. No stage directions, no shot numbers, no timestamps, no brackets.
- Make it sound like a mature, passionate comic enthusiast explaining an unbelievable moment to a friend.
"""

DOOM_DEMO_SCRIPT = """In the entire history of Marvel Comics, this is the most terrifying Doctor Doom moment ever written.

During Secret Wars, Doctor Doom took the power of the Beyonders and became God Emperor Doom, ruling over Battleworld. But then... Thanos arrived.

Thanos looked straight into the eyes of a literal god and laughed. He told Doom: "You are a weak god. A pretender. It is YOU who should bow before ME."

Doom didn't flinch. He calmly looked at the Mad Titan and asked a simple question: "Do you have an Infinity Gauntlet now?"

Thanos smirked and said: "I do not. Yet I remain Thanos. And for you, that will be enough."

Big mistake. Without saying another word, God Emperor Doom stepped forward and punched straight into Thanos's chest.

In one effortless motion, Doom ripped Thanos's entire skeleton and spine straight out of his body. As the Mad Titan dissolved into dust, Doom coldly whispered: "That appears... untrue."
"""

# Preset directorial camera movements matching the 7 story beats (4K pre-scaled, buttery-smooth)
DOOM_DIRECTOR_BEATS = [
    {
        "id": 1,
        "name": "Hook: God Emperor Doom descends (Slow Push-in)",
        "dur": 5.60,
        "motion": "scale=4320:7680,zoompan=z='1.0+0.16*(on/168)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=168:s=1080x1920:fps=30"
    },
    {
        "id": 2,
        "name": "Context: Battleworld standoff with Thanos (Smooth Horizontal Pan)",
        "dur": 9.90,
        "motion": "scale=4320:7680,zoompan=z='1.15':x='(iw-iw/zoom)*(on/297)':y='(ih-ih/zoom)/2':d=297:s=1080x1920:fps=30"
    },
    {
        "id": 3,
        "name": "Dialogue: Thanos laughs & demands Doom bow (Smooth Push-in)",
        "dur": 10.50,
        "motion": "scale=4320:7680,zoompan=z='1.02+0.16*(on/315)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=315:s=1080x1920:fps=30"
    },
    {
        "id": 4,
        "name": "Standoff: Doom's cold metallic mask eyes (Intense Slow Push-in)",
        "dur": 7.10,
        "motion": "scale=4320:7680,zoompan=z='1.05+0.15*(on/213)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=213:s=1080x1920:fps=30"
    },
    {
        "id": 5,
        "name": "Conflict: Thanos smirk & fatal arrogance (Smooth Pull-Back)",
        "dur": 7.40,
        "motion": "scale=4320:7680,zoompan=z='1.18-0.13*(on/222)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=222:s=1080x1920:fps=30"
    },
    {
        "id": 6,
        "name": "Action Beat: Doom punches into Thanos's chest (Dynamic Action Punch-in)",
        "dur": 7.30,
        "motion": "scale=4320:7680,zoompan=z='1.02+0.23*(on/219)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=219:s=1080x1920:fps=30"
    },
    {
        "id": 7,
        "name": "Climax Splash: Doom holds spine & skull (Smooth Vertical Pan Down)",
        "dur": 11.46,
        "motion": "scale=4320:7680,zoompan=z='1.18':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*(on/344)':d=344:s=1080x1920:fps=30"
    },
]


# ─── 1. AMBIENT BLUR 9:16 PANEL FORMATTER ────────────────────────────
def format_comic_panel_vertical(
    input_path: Path,
    output_path: Path,
    target_w: int = VIDEO_WIDTH,
    target_h: int = VIDEO_HEIGHT,
    blur_radius: int = 28,
) -> Path:
    """Format comic panel into 9:16 vertical canvas with Gaussian blurred background."""
    img = Image.open(input_path).convert("RGB")
    w, h = img.size

    if w == target_w and h == target_h:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path, quality=95)
        return output_path

    # Step 1: Ambient background
    scale_bg = max(target_w / w, target_h / h)
    bg_w, bg_h = int(w * scale_bg), int(h * scale_bg)
    bg = img.resize((bg_w, bg_h), Image.Resampling.LANCZOS)
    crop_left = (bg_w - target_w) // 2
    crop_top = (bg_h - target_h) // 2
    bg = bg.crop((crop_left, crop_top, crop_left + target_w, crop_top + target_h))
    bg = bg.filter(ImageFilter.GaussianBlur(blur_radius))
    bg = ImageEnhance.Brightness(bg).enhance(0.82)

    # Step 2: Crisp centered foreground
    scale_fg = min(target_w / w, target_h / h)
    fg_w, fg_h = int(w * scale_fg), int(h * scale_fg)
    fg = img.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    paste_x = (target_w - fg_w) // 2
    paste_y = (target_h - fg_h) // 2
    bg.paste(fg, (paste_x, paste_y))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    bg.save(output_path, quality=95)
    return output_path


# ─── 2. CINEMATIC CAMERA MOTION ENGINE ──────────────────────────────
def generate_camera_motion_clips(
    scenes: list[Path],
    durations: list[float],
    output_dir: Path,
    ffmpeg_exe: str,
    custom_motions: list[str] | None = None,
) -> list[Path]:
    """Generate dynamic camera movements (push-ins, pans, punch-ins) with 4K pre-scaling for zero-jitter smoothness."""
    output_dir.mkdir(parents=True, exist_ok=True)
    motion_clips = []

    print(f"🎬 Generating buttery-smooth camera movements for {len(scenes)} shots (4K pre-scaled)...")
    for i, (scene, dur) in enumerate(zip(scenes, durations)):
        frames = int(dur * FPS)

        if custom_motions and i < len(custom_motions):
            vf = custom_motions[i]
        else:
            # 4K pre-scaled, closed-form smooth motion presets
            presets = [
                f"scale=4320:7680,zoompan=z='1.0+0.16*(on/{frames})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.15':x='(iw-iw/zoom)*(on/{frames})':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.02+0.16*(on/{frames})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.05+0.15*(on/{frames})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.18-0.13*(on/{frames})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.02+0.23*(on/{frames})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
                f"scale=4320:7680,zoompan=z='1.18':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*(on/{frames})':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS}",
            ]
            vf = presets[i % len(presets)]

        clip_path = output_dir / f"shot_{i+1:02d}.mp4"
        motion_clips.append(clip_path)

        cmd = [
            ffmpeg_exe,
            "-y",
            "-loop", "1",
            "-i", str(scene.resolve().as_posix()),
            "-vf", vf,
            "-t", f"{dur:.2f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            str(clip_path.resolve().as_posix()),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Failed to generate camera motion for shot {i+1}: {res.stderr[-300:]}")
        print(f"   🎥 Shot {i+1} ({dur:.1f}s): {scene.name} -> {clip_path.name}")

    return motion_clips


# ─── 3. CINEMATIC SOUND DESIGN ENGINE ────────────────────────────────
def build_cinematic_soundtrack(
    total_duration: float,
    impact_cues: list[float],
    output_wav: Path,
) -> Path:
    """Synthesizes a dark cinematic ambient drone and dramatic sub-bass impacts."""
    sr = 44100
    n_samples = int(sr * total_duration)
    t = np.linspace(0, total_duration, n_samples, endpoint=False)

    # 1. Dark sub-bass tension drone (A1 55Hz, C2 65.4Hz minor third)
    lfo1 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.12 * t)
    lfo2 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.08 * t)
    drone = (
        0.35 * np.sin(2 * np.pi * 55.0 * t) * lfo1
        + 0.25 * np.sin(2 * np.pi * 65.41 * t) * lfo2
        + 0.20 * np.sin(2 * np.pi * 82.41 * t)
        + 0.15 * np.sin(2 * np.pi * 110.0 * t) * (1 - lfo1)
    )
    rumble = np.random.normal(0, 0.04, n_samples)
    drone = drone + rumble
    kernel_size = 80
    drone = np.convolve(drone, np.ones(kernel_size) / kernel_size, mode="same")
    ambient_layer = drone * 0.12  # Soft tension bed

    # 2. Sub-bass impacts
    impact_layer = np.zeros(n_samples)
    imp_samples = int(sr * 2.5)
    it = np.linspace(0, 2.5, imp_samples)
    freq = 45 + 65 * np.exp(-it * 4.0)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    impact_wave = (np.sin(phase) * np.exp(-it * 2.2) * 0.7 + np.random.normal(0, 0.4, imp_samples) * np.exp(-it * 18.0) * 0.4)

    for cue in impact_cues:
        if cue < total_duration:
            start_idx = int(cue * sr)
            end_idx = min(n_samples, start_idx + len(impact_wave))
            length = end_idx - start_idx
            impact_layer[start_idx:end_idx] += impact_wave[:length] * 0.35

    soundtrack = np.clip(ambient_layer + impact_layer, -0.95, 0.95)
    soundtrack_int16 = np.int16(soundtrack * 32767)

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    wav_out = wave.open(str(output_wav), "wb")
    wav_out.setnchannels(1)
    wav_out.setsampwidth(2)
    wav_out.setframerate(sr)
    wav_out.writeframes(soundtrack_int16.tobytes())
    wav_out.close()
    return output_wav


def mix_voice_and_soundtrack(
    voice_path: Path,
    soundtrack_path: Path,
    output_audio: Path,
    ffmpeg_exe: str,
) -> Path:
    """Mixes voiceover narration with cinematic soundtrack using FFmpeg."""
    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", str(voice_path.resolve().as_posix()),
        "-i", str(soundtrack_path.resolve().as_posix()),
        "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.9[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_audio.resolve().as_posix())
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Audio mix failed: {res.stderr[-300:]}")
    return output_audio


# ─── 4. AI SCRIPT GENERATION ─────────────────────────────────────────
def generate_comic_script(story: str, character: str = "Comic Character") -> str:
    """Generate high-retention comic explanation script using Gemini."""
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        return DOOM_DEMO_SCRIPT

    from google import genai
    from google.genai import errors as genai_errors

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = MASTER_SCRIPT_PROMPT.format(story=story, character=character)

    for model_name in ["gemini-3.5-flash", "gemini-3.5-flash-lite"]:
        for attempt in range(1, 4):
            try:
                res = client.models.generate_content(model=model_name, contents=prompt)
                script = res.text.strip()
                return script
            except Exception:
                time.sleep(attempt * 3)

    return DOOM_DEMO_SCRIPT


# ─── 5. VOICE SYNTHESIS & TIMED SUBTITLES ────────────────────────────
async def generate_narration_audio(
    script_text: str,
    output_audio: Path,
    output_srt: Path,
    voice: str = "en-US-ChristopherNeural",
    rate: str = "+12%",
) -> tuple[Path, Path]:
    """Generate voiceover audio and word-aligned SRT subtitles using Edge-TTS."""
    print(f"🎤 Synthesizing narration with {voice} (rate: {rate})...")
    comm = edge_tts.Communicate(script_text, voice=voice, rate=rate, boundary="WordBoundary")
    submaker = edge_tts.SubMaker()

    output_audio.parent.mkdir(parents=True, exist_ok=True)
    with open(output_audio, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                submaker.feed(chunk)

    output_srt.write_text(submaker.get_srt(), encoding="utf-8")
    return output_audio, output_srt


# ─── 6. ASS SUBTITLE STYLER ──────────────────────────────────────────
def _to_ass_time(ts: str) -> str:
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    h = int(parts[0])
    m = parts[1]
    s = f"{float(parts[2]):05.2f}"
    return f"{h}:{m}:{s}"


def create_ass_subtitles(srt_path: Path, ass_path: Path) -> Path:
    """Format SRT into viral yellow-and-black ASS subtitles (lower third, 3 words/chunk)."""
    content = srt_path.read_text(encoding="utf-8")
    pattern = r"(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*\r?\n(.+?)(?=\r?\n\r?\n|\Z)"
    matches = list(re.finditer(pattern, content, re.DOTALL))

    entries = []
    for m in matches:
        start_str, end_str, text = m.groups()
        clean = text.strip().replace("\r", "").replace("\n", " ")
        if clean:
            entries.append({"start": start_str, "end": end_str, "text": clean})

    groups = []
    for i in range(0, len(entries), SUBTITLE_WORDS_PER_GROUP):
        chunk = entries[i : i + SUBTITLE_WORDS_PER_GROUP]
        if chunk:
            groups.append({
                "start": _to_ass_time(chunk[0]["start"]),
                "end": _to_ass_time(chunk[-1]["end"]),
                "text": " ".join(c["text"] for c in chunk).upper(),
            })

    ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{SUBTITLE_FONT_NAME},{SUBTITLE_FONT_SIZE},{SUBTITLE_PRIMARY_COLOR},&H000000FF,{SUBTITLE_OUTLINE_COLOR},&H80000000,-1,0,0,0,100,100,2,0,1,{SUBTITLE_OUTLINE_WIDTH},{SUBTITLE_SHADOW_DEPTH},2,40,40,{SUBTITLE_MARGIN_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for g in groups:
        ass_content += f"Dialogue: 0,{g['start']},{g['end']},Default,,0,0,0,,{g['text']}\n"

    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text(ass_content, encoding="utf-8")
    return ass_path


# ─── 7. MASTER COMIC PIPELINE ────────────────────────────────────────
def run_comic_pipeline(
    project_name: str,
    story: str | None = None,
    character: str = "Comic Character",
    script_path: Path | None = None,
    panels_dir: Path | None = None,
) -> Path:
    """Executes the complete master comic video generation workflow."""
    print("=" * 65)
    print(f"🎬 MASTER COMIC VIDEO DIRECTOR: [{project_name}]")
    print("=" * 65)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    project_dir = BASE_DIR / "comic_projects" / project_name
    project_dir.mkdir(parents=True, exist_ok=True)
    formatted_scenes_dir = project_dir / "formatted_scenes"
    formatted_scenes_dir.mkdir(parents=True, exist_ok=True)

    # 1. Resolve Script
    script_file = project_dir / "script.txt"
    if script_path and script_path.exists():
        script_text = script_path.read_text(encoding="utf-8").strip()
    elif script_file.exists():
        script_text = script_file.read_text(encoding="utf-8").strip()
    elif story:
        print(f"📝 Generating script for: {story}")
        script_text = generate_comic_script(story, character)
        script_file.write_text(script_text, encoding="utf-8")
    else:
        print("ℹ️ Using Master Reference Script (Doctor Doom vs Thanos).")
        script_text = DOOM_DEMO_SCRIPT
        script_file.write_text(script_text, encoding="utf-8")

    # 2. Voiceover & Word Alignment
    voice_audio = project_dir / "narration.mp3"
    srt_path = project_dir / "narration.srt"
    asyncio.run(
        generate_narration_audio(
            script_text=script_text,
            output_audio=voice_audio,
            output_srt=srt_path,
        )
    )

    audio_clip = AudioFileClip(str(voice_audio))
    total_dur = audio_clip.duration
    audio_clip.close()
    print(f"⏱️ Audio Duration: {total_dur:.2f}s")

    # 3. Resolve Panels & Generate Camera Motion Clips
    is_doom = project_name.lower() in ["doctor_doom_rips_thanos_spine", "doctor_doom_vs_thanos"]

    motion_clips_dir = project_dir / "motion_clips"

    if is_doom:
        # ── DOOM DEMO (hardcoded traversal) ───────────────────────────
        print("🎥 CINEMATIC TRAVERSAL MODE — full-content camera pans")
        motion_clips = extract_and_render_traversal_shots(
            beats=DOOM_TRAVERSAL_BEATS,
            output_dir=motion_clips_dir,
            ffmpeg_exe=ffmpeg_exe,
        )
        durations = [b["dur"] for b in DOOM_TRAVERSAL_BEATS]

    elif panels_dir and panels_dir.exists() and story:
        # ── UNIVERSAL AUTO-ANALYSIS MODE ──────────────────────────────
        # Uses Gemini Vision to analyze comic pages, pick scenes, and
        # generate traversal beats automatically. Works for ANY comic.
        print("🤖 UNIVERSAL AUTO-ANALYSIS MODE — Gemini Vision")

        # Check if we already have cached analysis
        analysis_cache = project_dir / "auto_analysis.json"
        if analysis_cache.exists():
            print("   📂 Loading cached analysis...")
            with open(analysis_cache, "r", encoding="utf-8") as f:
                cached = json.load(f)
            traversal_beats = cached["traversal_beats"]
            # Update script if we got a better one from AI
            if cached.get("script") and not script_path:
                ai_script = cached["script"]
                word_count = len(ai_script.split())
                if 100 <= word_count <= 180:
                    script_text = ai_script
                    script_file.write_text(script_text, encoding="utf-8")
                    # Re-generate voice with AI script
                    asyncio.run(
                        generate_narration_audio(
                            script_text=script_text,
                            output_audio=voice_audio,
                            output_srt=srt_path,
                        )
                    )
                    audio_clip = AudioFileClip(str(voice_audio))
                    total_dur = audio_clip.duration
                    audio_clip.close()
                    print(f"   ⏱️ Updated audio duration: {total_dur:.2f}s")
        else:
            # Run fresh analysis
            analysis_result = auto_analyze_comic(
                pages_dir=panels_dir,
                story_context=story,
                num_beats=7,
            )
            traversal_beats = analysis_result["traversal_beats"]

            # Use AI-generated script if no custom script provided
            if not script_path and analysis_result.get("script"):
                ai_script = analysis_result["script"]
                word_count = len(ai_script.split())
                if 100 <= word_count <= 180:
                    script_text = ai_script
                    script_file.write_text(script_text, encoding="utf-8")
                    # Re-generate voice with AI script
                    asyncio.run(
                        generate_narration_audio(
                            script_text=script_text,
                            output_audio=voice_audio,
                            output_srt=srt_path,
                        )
                    )
                    audio_clip = AudioFileClip(str(voice_audio))
                    total_dur = audio_clip.duration
                    audio_clip.close()
                    print(f"   ⏱️ Updated audio duration: {total_dur:.2f}s")

            # Cache the analysis for re-runs
            cache_data = {
                "traversal_beats": traversal_beats,
                "script": analysis_result.get("script", ""),
                "story_summary": analysis_result.get("story_summary", ""),
            }
            with open(analysis_cache, "w", encoding="utf-8") as f:
                json.dump(cache_data, f, indent=2)
            print(f"   💾 Analysis cached to {analysis_cache.name}")

        # Render traversal clips
        # First, normalize beat durations to match the audio length
        beat_total = sum(b["dur"] for b in traversal_beats)
        if abs(beat_total - total_dur) > 2.0:
            print(f"   ⚡ Normalizing beat durations: {beat_total:.1f}s → {total_dur:.1f}s")
            scale = total_dur / beat_total
            for b in traversal_beats:
                b["dur"] = round(b["dur"] * scale, 2)
            # Fix rounding error on last beat
            adjusted = sum(b["dur"] for b in traversal_beats)
            traversal_beats[-1]["dur"] = round(traversal_beats[-1]["dur"] + (total_dur - adjusted), 2)

        print("🎥 CINEMATIC TRAVERSAL — rendering auto-analyzed beats")
        motion_clips = extract_and_render_traversal_shots(
            beats=traversal_beats,
            output_dir=motion_clips_dir,
            ffmpeg_exe=ffmpeg_exe,
        )
        durations = [b["dur"] for b in traversal_beats]

    elif panels_dir and panels_dir.exists():
        # ── FALLBACK: Raw panels → cover crop + generic zoompan ───────
        scene_paths = []
        raw_panels = sorted(
            [p for p in panels_dir.iterdir() if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]]
        )
        if raw_panels:
            print(f"🖼️ Formatting {len(raw_panels)} raw panels to 1080x1920 (Full-Frame Cover Crop)...")
            from panel_extractor import _cover_crop_to_target
            for i, rp in enumerate(raw_panels, start=1):
                out_p = formatted_scenes_dir / f"scene_{i:02d}.jpg"
                img = Image.open(rp).convert("RGB")
                img = _cover_crop_to_target(img)
                img.save(str(out_p), quality=95)
                scene_paths.append(out_p)

        if not scene_paths:
            raise FileNotFoundError("No comic panels available!")

        durations = [total_dur / len(scene_paths)] * len(scene_paths)
        motion_clips = generate_camera_motion_clips(
            scenes=scene_paths,
            durations=durations,
            output_dir=motion_clips_dir,
            ffmpeg_exe=ffmpeg_exe,
        )

    else:
        raise FileNotFoundError("No comic panels directory provided! Use --panels <dir>")

    # 4. Sound Design (Tension Drone + Action Impacts)
    soundtrack_wav = project_dir / "soundtrack.wav"
    if "doom" in project_name.lower() and is_doom:
        impact_cues = [40.5, 46.0, 49.5]
    else:
        # Auto-compute impact cues at ~70%, 80%, 90% of total duration
        # These align with the conflict/climax beats in any story
        impact_cues = [total_dur * 0.68, total_dur * 0.80, total_dur * 0.90]
    build_cinematic_soundtrack(total_dur, impact_cues, soundtrack_wav)

    final_audio = project_dir / "final_mixed_audio.aac"
    mix_voice_and_soundtrack(voice_audio, soundtrack_wav, final_audio, ffmpeg_exe)
    print(f"🔊 Sound design mixed successfully: {final_audio.name}")

    # 7. Subtitles & Master FFmpeg Compositing
    ass_path = project_dir / "subtitles.ass"
    create_ass_subtitles(srt_path, ass_path)

    concat_txt = project_dir / "motion_clips_concat.txt"
    lines = [f"file '{c.resolve().as_posix()}'" for c in motion_clips]
    concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

    output_path = OUTPUT_DIR / f"{project_name}.mp4"
    rel_ass = ass_path.relative_to(BASE_DIR).as_posix()
    rel_concat = concat_txt.relative_to(BASE_DIR).as_posix()

    print(f"🎬 Compiling Master Short with burned ASS subtitles: {output_path.name}...")
    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", rel_concat,
        "-i", str(final_audio.resolve().as_posix()),
        "-vf", f"fps={FPS},ass=filename={rel_ass}",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-shortest",
        str(output_path.resolve().as_posix()),
    ]

    t0 = time.time()
    res = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Master render failed: {res.stderr[-400:]}")

    render_dur = time.time() - t0
    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"\n🎉 SUCCESS! Master Cinematic Comic Short completed in {render_dur:.2f}s!")
    print(f"   Output File: {output_path} ({size_mb:.2f} MB)")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Comic Video Director — Cinematic Comic Shorts Engine")
    parser.add_argument("--demo", action="store_true", help="Generate the Doctor Doom vs Thanos master short (full-frame)")
    parser.add_argument("--project", type=str, default="Doctor_Doom_Rips_Thanos_Spine", help="Project name")
    parser.add_argument("--story", type=str, help="Story prompt to generate narration script with Gemini")
    parser.add_argument("--character", type=str, default="Comic Character", help="Featured character")
    parser.add_argument("--script", type=Path, help="Path to custom script.txt")
    parser.add_argument("--panels", type=Path, help="Path to folder containing raw comic panel images")

    args = parser.parse_args()

    panels_path = args.panels

    run_comic_pipeline(
        project_name=args.project,
        story=args.story,
        character=args.character,
        script_path=args.script,
        panels_dir=panels_path,
    )


if __name__ == "__main__":
    main()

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
    TTS_VOICE,
    TTS_RATE,
    GEMINI_API_KEYS,
)
from gemini_client import generate_with_fallback

from panel_extractor import extract_directorial_scenes, DOOM_ROI_MAP
from cinematic_traversal import (
    extract_and_render_traversal_shots,
    DOOM_TRAVERSAL_BEATS,
)
from comic_analyzer import auto_analyze_comic
from subtitle_renderer import create_ass_subtitles

MASTER_SCRIPT_PROMPT = """You are a fast-paced, fluent comic-book storyteller for YouTube Shorts (like Comics Explained #Shorts).

Story / Event: "{story}"
Featured Character: "{character}"

Write a smooth, high-retention narration script following these strict rules:
1. HOOK (0-4s): Punchy, conversational opener that grabs attention immediately (e.g., "Check this out...", "In Marvel Comics, {character} has had some ridiculously OP moments...").
2. CONTEXT & ESCALATION (4-24s): Smoothly set the stakes and build the confrontation in natural spoken language.
3. CLIMAX & PAYOFF (24-45s): Deliver the turning point and epic/brutal payoff with energy.
4. CLOSER (45-53s): Crisp final punchline plus a brief natural CTA (e.g., "Make sure you follow for more.").

STRICT CONSTRAINTS:
- Script MUST be between 170 and 195 words (so at +22% speech rate it runs ~50-53 seconds).
- Keep the flow continuous and conversational — avoid stiff narrator clichés or excessive "..." pauses.
- Return ONLY the spoken narration text. No stage directions, shot numbers, timestamps, or brackets.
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
    mode: str = "pulse",
) -> Path:
    """Synthesizes background beat: 'pulse' (clean synth bed) or 'phonk' (132 BPM 808 bass edit)."""
    sr = 44100
    n_samples = int(sr * total_duration)
    t = np.linspace(0, total_duration, n_samples, endpoint=False)
    rng = np.random.default_rng(42)

    if mode == "phonk":
        # 132 BPM Phonk / Trap 808 Bass Edit (2.20 beats/sec)
        bps = 132.0 / 60.0
        beat_pos = t * bps
        beat_phase = beat_pos % 1.0
        bar_idx = (beat_pos.astype(int) // 4) % 4

        # Saturated 808 sub-bass + kick transient on beats
        kick_pitch = 42.0 + 75.0 * np.exp(-beat_phase * 18.0)
        kick_phase = 2 * np.pi * np.cumsum(kick_pitch) / sr
        kick = np.sin(kick_phase) * np.exp(-beat_phase * 5.5)

        sub_roots = np.array([46.25, 41.20, 51.91, 38.89])[bar_idx]
        sub_phase = 2 * np.pi * np.cumsum(sub_roots) / sr
        sub_808 = np.tanh(2.4 * np.sin(sub_phase)) * (0.55 + 0.45 * np.exp(-beat_phase * 3.5))

        # Crisp clap on beats 2 & 4 + 16th hi-hats
        is_clap = ((beat_pos.astype(int) % 2) == 1).astype(np.float32)
        clap = rng.normal(0, 0.35, n_samples) * np.exp(-beat_phase * 22.0) * is_clap
        hat_phase = (beat_pos * 2.0) % 1.0
        hats = rng.normal(0, 0.14, n_samples) * np.exp(-hat_phase * 34.0)

        # Signature dark phonk cowbell lead (sparse rhythmic hook)
        step = (beat_pos * 2.0).astype(int) % 8
        cow_freqs = np.array([587.3, 0.0, 659.3, 587.3, 784.0, 0.0, 698.5, 587.3])[step]
        cow_env = np.exp(-((beat_pos * 2.0) % 1.0) * 14.0) * (cow_freqs > 0)
        cow_phase = 2 * np.pi * np.cumsum(np.maximum(cow_freqs, 1.0)) / sr
        cowbell = (0.6 * np.sin(cow_phase) + 0.4 * np.sin(1.5 * cow_phase)) * cow_env * 0.18

        # Build-up / drop dynamics: softer intro (0..4s), full 808 energy after 4s
        drop_env = np.where(t < 3.5, 0.45, 1.0)
        music_bed = (0.42 * sub_808 + 0.32 * kick + 0.18 * clap + 0.12 * hats + cowbell) * drop_env * 0.24
    else:
        beat_phase = (t * 2.0) % 1.0
        kick_env = np.exp(-beat_phase * 9.0)
        hat_phase = (t * 4.0) % 1.0
        hat_env = np.exp(-hat_phase * 28.0)

        bar_idx = ((t / 2.0).astype(int)) % 4
        roots = np.array([55.0, 43.65, 65.41, 49.0])[bar_idx]
        bass_phase = 2 * np.pi * np.cumsum(roots) / sr
        synth_bass = np.sin(bass_phase) * (0.45 + 0.55 * kick_env)
        pad = (
            0.22 * np.sin(2 * bass_phase)
            + 0.14 * np.sin(3 * bass_phase)
            + 0.08 * np.sin(4 * bass_phase) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
        )
        pulse_tick = rng.normal(0, 0.05, n_samples) * hat_env
        music_bed = (0.38 * synth_bass + 0.30 * pad + pulse_tick) * 0.14

    # Sub-bass transition impacts
    impact_layer = np.zeros(n_samples)
    imp_samples = int(sr * 1.4)
    it = np.linspace(0, 1.4, imp_samples)
    freq = 48 + 55 * np.exp(-it * 5.0)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    impact_wave = np.sin(phase) * np.exp(-it * 3.0) * 0.55

    for cue in impact_cues:
        if cue < total_duration:
            start_idx = int(cue * sr)
            end_idx = min(n_samples, start_idx + len(impact_wave))
            length = end_idx - start_idx
            impact_layer[start_idx:end_idx] += impact_wave[:length] * 0.32

    soundtrack = np.clip(music_bed + impact_layer, -0.95, 0.95)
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
    bass_boost: bool = False,
    music_vol: float = 0.35,
) -> Path:
    """Mixes crisp (optionally bass-boosted) voiceover with background music."""
    voice_chain = "[0:a]volume=1.18"
    if bass_boost:
        voice_chain += ",equalizer=f=95:width_type=h:width=85:g=6,bass=g=5:f=135,acompressor=threshold=-16dB:ratio=2.5"
    voice_chain += "[v]"
    filter_complex = f"{voice_chain};[1:a]volume={music_vol:.2f}[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]"

    cmd = [
        ffmpeg_exe,
        "-y",
        "-i", str(voice_path.resolve().as_posix()),
        "-i", str(soundtrack_path.resolve().as_posix()),
        "-filter_complex", filter_complex,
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
    if not GEMINI_API_KEYS:
        return DOOM_DEMO_SCRIPT

    prompt = MASTER_SCRIPT_PROMPT.format(story=story, character=character)
    try:
        res = generate_with_fallback(prompt)
        return res.text.strip()
    except Exception as e:
        print(f"   ⚠️ Script generation fallback triggered ({e})")
        return DOOM_DEMO_SCRIPT


# ─── 5. VOICE SYNTHESIS & TIMED SUBTITLES ────────────────────────────
async def generate_narration_audio(
    script_text: str,
    output_audio: Path,
    output_srt: Path,
    voice: str = TTS_VOICE,
    rate: str = TTS_RATE,
    pitch: str = "+0Hz",
) -> tuple[Path, Path]:
    """Generate voiceover audio and word-aligned SRT subtitles using Edge-TTS with retry & fallback."""
    voices_to_try = [voice]
    for fallback in ("en-US-AndrewNeural", "en-US-BrianMultilingualNeural", "en-US-ChristopherNeural"):
        if fallback not in voices_to_try:
            voices_to_try.append(fallback)

    output_audio.parent.mkdir(parents=True, exist_ok=True)
    last_err = None

    for v in voices_to_try:
        for attempt in range(1, 4):
            try:
                print(f"🎤 Synthesizing narration with {v} (rate: {rate}, pitch: {pitch}, attempt {attempt})...")
                comm = edge_tts.Communicate(script_text, voice=v, rate=rate, pitch=pitch, boundary="WordBoundary")
                submaker = edge_tts.SubMaker()

                audio_chunks = bytearray()
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        audio_chunks.extend(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        submaker.feed(chunk)

                if not audio_chunks:
                    raise RuntimeError("Edge-TTS returned empty audio stream")

                output_audio.write_bytes(bytes(audio_chunks))
                output_srt.write_text(submaker.get_srt(), encoding="utf-8")
                return output_audio, output_srt
            except Exception as e:
                last_err = e
                print(f"   ⚠️ Edge-TTS error ({v}, attempt {attempt}): {e}")
                await asyncio.sleep(attempt * 2)

    raise RuntimeError(f"Edge-TTS failed after all retries and fallback voices: {last_err}")


def _synthesize_and_measure(
    script_text: str,
    voice_audio: Path,
    srt_path: Path,
    voice: str = TTS_VOICE,
    rate: str = TTS_RATE,
    pitch: str = "+0Hz",
) -> float:
    """Synthesize narration audio + SRT and return exact duration in seconds."""
    asyncio.run(
        generate_narration_audio(
            script_text=script_text,
            output_audio=voice_audio,
            output_srt=srt_path,
            voice=voice,
            rate=rate,
            pitch=pitch,
        )
    )
    audio_clip = AudioFileClip(str(voice_audio))
    dur = audio_clip.duration
    audio_clip.close()
    return dur


# ─── 7. MASTER COMIC PIPELINE ────────────────────────────────────────
def run_comic_pipeline(
    project_name: str,
    story: str | None = None,
    character: str = "Comic Character",
    script_path: Path | None = None,
    panels_dir: Path | None = None,
    voice: str = TTS_VOICE,
    rate: str = TTS_RATE,
    pitch: str = "+0Hz",
    bass_boost: bool = False,
    style: str = "comics_explained",
    title_hook: str | None = None,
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

    # 1. Resolve Script & Voiceover (skip redundant pre-TTS if fresh auto-analysis will generate script)
    script_file = project_dir / "script.txt"
    voice_audio = project_dir / "narration.mp3"
    srt_path = project_dir / "narration.srt"
    analysis_cache = project_dir / "auto_analysis.json"
    is_doom = project_name.lower() in ["doctor_doom_rips_thanos_spine", "doctor_doom_vs_thanos"]
    will_auto_generate_script = (
        not is_doom
        and panels_dir is not None
        and panels_dir.exists()
        and bool(story)
        and not (script_path and script_path.exists())
        and not script_file.exists()
        and not analysis_cache.exists()
    )

    total_dur = 53.0
    if not will_auto_generate_script:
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

        total_dur = _synthesize_and_measure(script_text, voice_audio, srt_path, voice=voice, rate=rate, pitch=pitch)
        print(f"⏱️ Audio Duration: {total_dur:.2f}s")

    # 3. Resolve Panels & Generate Camera Motion Clips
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
                if 150 <= word_count <= 215 or not voice_audio.exists():
                    script_text = ai_script
                    script_file.write_text(script_text, encoding="utf-8")
                    total_dur = _synthesize_and_measure(script_text, voice_audio, srt_path, voice=voice, rate=rate, pitch=pitch)
                    print(f"   ⏱️ Updated audio duration: {total_dur:.2f}s")
        else:
            # Run fresh analysis
            analysis_result = auto_analyze_comic(
                pages_dir=panels_dir,
                story_context=story,
                num_beats=10,
            )
            traversal_beats = analysis_result["traversal_beats"]

            # Use AI-generated script if no custom script provided
            if not script_path and analysis_result.get("script"):
                ai_script = analysis_result["script"]
                word_count = len(ai_script.split())
                if 150 <= word_count <= 215 or not voice_audio.exists():
                    script_text = ai_script
                    script_file.write_text(script_text, encoding="utf-8")
                    total_dur = _synthesize_and_measure(script_text, voice_audio, srt_path, voice=voice, rate=rate, pitch=pitch)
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

        # Render traversal clips (pad non-final clips by TRANSITION_DUR for smooth xfade overlap)
        transition_dur = 0.14
        beat_total = sum(b["dur"] for b in traversal_beats)
        if abs(beat_total - total_dur) > 0.5:
            print(f"   ⚡ Normalizing beat durations: {beat_total:.1f}s → {total_dur:.1f}s")
            scale = total_dur / beat_total
            for b in traversal_beats:
                b["dur"] = round(b["dur"] * scale, 2)
            adjusted = sum(b["dur"] for b in traversal_beats)
            traversal_beats[-1]["dur"] = round(traversal_beats[-1]["dur"] + (total_dur - adjusted), 2)

        durations = [b["dur"] for b in traversal_beats]
        render_beats = []
        for idx, b in enumerate(traversal_beats):
            b_copy = dict(b)
            if idx < len(traversal_beats) - 1:
                b_copy["dur"] = round(b["dur"] + transition_dur, 2)
            render_beats.append(b_copy)

        print(f"🎥 CINEMATIC TRAVERSAL — rendering auto-analyzed beats (style={style})")
        motion_clips = extract_and_render_traversal_shots(
            beats=render_beats,
            output_dir=motion_clips_dir,
            ffmpeg_exe=ffmpeg_exe,
            peak_style=(style == "peak"),
        )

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

    # 4. Sound Design (Phonk 808 Edit or Clean Synth Pulse + Action Impacts)
    soundtrack_wav = project_dir / "soundtrack.wav"
    if "doom" in project_name.lower() and is_doom:
        impact_cues = [40.5, 46.0, 49.5]
    else:
        impact_cues = [total_dur * 0.25, total_dur * 0.50, total_dur * 0.72, total_dur * 0.86]
    sound_mode = "phonk" if style == "peak" else "pulse"
    build_cinematic_soundtrack(total_dur, impact_cues, soundtrack_wav, mode=sound_mode)

    final_audio = project_dir / "final_mixed_audio.aac"
    mix_voice_and_soundtrack(
        voice_audio, soundtrack_wav, final_audio, ffmpeg_exe,
        bass_boost=bass_boost,
        music_vol=(0.45 if style == "peak" else 0.35),
    )
    print(f"🔊 Sound design mixed successfully ({sound_mode}, bass_boost={bass_boost}): {final_audio.name}")

    # 7. Subtitles & Master FFmpeg Compositing (snappy slide/flash transitions + burned ASS)
    ass_path = project_dir / "subtitles.ass"
    create_ass_subtitles(srt_path, ass_path, title_hook=title_hook)

    output_path = OUTPUT_DIR / f"{project_name}.mp4"
    rel_ass = ass_path.relative_to(BASE_DIR).as_posix()

    print(f"🎬 Compiling Master Short with transitions & subtitles: {output_path.name}...")

    if len(motion_clips) > 1 and not is_doom and len(durations) == len(motion_clips):
        transition_dur = 0.14
        if style == "peak":
            transitions = ["fadewhite", "slideleft", "fadewhite", "slideright", "zoomin"]
        else:
            transitions = ["slideleft", "slideright", "fade", "slideleft", "fade"]
        cmd = [ffmpeg_exe, "-y"]
        for c in motion_clips:
            cmd.extend(["-i", str(c.resolve().as_posix())])
        audio_idx = len(motion_clips)
        cmd.extend(["-i", str(final_audio.resolve().as_posix())])

        fc_parts = []
        for idx in range(len(motion_clips)):
            fc_parts.append(f"[{idx}:v]fps={FPS},settb=AVTB,format=yuv420p[v{idx}]")

        prev_label = "v0"
        offset = 0.0
        for idx in range(len(motion_clips) - 1):
            offset += durations[idx]
            trans = transitions[idx % len(transitions)]
            out_label = f"xf{idx}"
            fc_parts.append(
                f"[{prev_label}][v{idx+1}]xfade=transition={trans}:duration={transition_dur:.2f}:offset={offset:.2f}[{out_label}]"
            )
            prev_label = out_label

        fc_parts.append(f"[{prev_label}]ass=filename={rel_ass}[vout]")
        filter_complex = ";".join(fc_parts)

        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[vout]",
            "-map", f"{audio_idx}:a",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-c:a", "aac",
            "-b:a", "192k",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-shortest",
            str(output_path.resolve().as_posix()),
        ])
    else:
        concat_txt = project_dir / "motion_clips_concat.txt"
        lines = [f"file '{c.resolve().as_posix()}'" for c in motion_clips]
        concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
        rel_concat = concat_txt.relative_to(BASE_DIR).as_posix()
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
    parser.add_argument("--voice", type=str, default=TTS_VOICE, help="Edge-TTS voice name")
    parser.add_argument("--rate", type=str, default=TTS_RATE, help="Edge-TTS speech rate (e.g. +28%%)")
    parser.add_argument("--pitch", type=str, default="+0Hz", help="Edge-TTS pitch shift (e.g. -10Hz for deeper bass voice)")
    parser.add_argument("--bass", action="store_true", help="Apply warm chest-bass EQ boost to voiceover")
    parser.add_argument("--style", type=str, default="comics_explained", choices=["comics_explained", "peak"], help="Edit style preset")
    parser.add_argument("--title", type=str, default=None, help="Optional opening title hook overlay (first 2.6s)")

    args = parser.parse_args()

    panels_path = args.panels

    run_comic_pipeline(
        project_name=args.project,
        story=args.story,
        character=args.character,
        script_path=args.script,
        panels_dir=panels_path,
        voice=args.voice,
        rate=args.rate,
        pitch=args.pitch,
        bass_boost=args.bass,
        style=args.style,
        title_hook=args.title,
    )


if __name__ == "__main__":
    main()

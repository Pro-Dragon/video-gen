"""
MMV Audio & Beat-Drop Engine v3

Supports:
- Preserving full 44.1 kHz stereo quality on external mastered tracks
- Synthesizing deep chest-bass Edge-TTS voice cues with exact `WordBoundary`
  word-level timings so on-screen text locks 1:1 with the voiceover
- Mixing subtle, non-intrusive bass voiceover cues onto stereo music
- Built-in orchestral/phonk drop synth fallback when no `--music` is supplied
"""
from __future__ import annotations

import asyncio
import io
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np

SR = 44100


async def _tts_with_boundaries_async(
    text: str,
    out_mp3: Path,
    voice: str,
    pitch: str,
    rate: str,
) -> list[dict]:
    voices = [voice, "en-US-AndrewNeural", "en-US-ChristopherNeural"]
    last_err = None
    for v in voices:
        for attempt in range(1, 3):
            try:
                comm = edge_tts.Communicate(text, voice=v, rate=rate, pitch=pitch, boundary="WordBoundary")
                data = bytearray()
                words: list[dict] = []
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        data.extend(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        offset_s = chunk["offset"] / 10_000_000.0
                        dur_s = chunk["duration"] / 10_000_000.0
                        words.append({
                            "word": chunk["text"].strip(),
                            "start": offset_s,
                            "end": offset_s + max(0.12, dur_s),
                        })
                if not data:
                    raise RuntimeError("Empty Edge-TTS stream")
                out_mp3.write_bytes(bytes(data))
                return words
            except Exception as exc:
                last_err = exc
                await asyncio.sleep(attempt)
    raise RuntimeError(f"Edge-TTS hook failed: {last_err}")


def synthesize_timed_bass_phrase(
    text: str,
    work_dir: Path,
    ffmpeg_exe: str,
    voice: str = "en-US-AndrewMultilingualNeural",
    pitch: str = "-16Hz",
    rate: str = "+4%",
    tag: str = "cue",
) -> tuple[np.ndarray, list[dict]]:
    """
    Synthesize a deep chest-bass voice cue and return:
    - stereo float32 PCM `(N, 2)` at 44100 Hz
    - word timing list `[{'word': str, 'start': float, 'end': float}, ...]`
    """
    raw_mp3 = work_dir / f"{tag}_raw.mp3"
    proc_wav = work_dir / f"{tag}_fx.wav"
    words = asyncio.run(_tts_with_boundaries_async(text, raw_mp3, voice=voice, pitch=pitch, rate=rate))

    # Warm, deep chest-bass presence without harsh loudness spikes
    af = (
        "equalizer=f=95:width_type=h:width=90:g=7,"
        "bass=g=5:f=130,"
        "treble=g=-2:f=4500,"
        "acompressor=threshold=-18dB:ratio=2.8,"
        "aecho=0.8:0.75:65|135:0.20|0.10"
    )
    cmd = [
        ffmpeg_exe, "-y",
        "-i", str(raw_mp3.resolve().as_posix()),
        "-af", af,
        "-ac", "2",
        "-ar", str(SR),
        "-f", "wav",
        str(proc_wav.resolve().as_posix()),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Voice cue FX failed: {res.stderr[-300:]}")

    with wave.open(str(proc_wav), "rb") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    stereo = pcm.reshape(-1, 2)
    # Normalize phrase peak cleanly so cue gains stay predictable
    peak = float(np.max(np.abs(stereo))) if len(stereo) else 1.0
    if peak > 1e-4:
        stereo = stereo / peak * 0.78
    return stereo, words


def load_external_music_stereo(music_path: Path, total_duration: float, ffmpeg_exe: str) -> np.ndarray:
    """Decode external audio file to stereo float32 `(N, 2)` at 44100 Hz."""
    cmd = [
        ffmpeg_exe, "-y",
        "-i", str(music_path.resolve().as_posix()),
        "-t", f"{total_duration:.3f}",
        "-ac", "2",
        "-ar", str(SR),
        "-f", "wav",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to load music {music_path}: {res.stderr.decode(errors='ignore')[-300:]}")
    with wave.open(io.BytesIO(res.stdout), "rb") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    stereo = pcm.reshape(-1, 2)
    target_n = int(SR * total_duration)
    if len(stereo) < target_n:
        stereo = np.pad(stereo, ((0, target_n - len(stereo)), (0, 0)))
    return stereo[:target_n]


def build_mmv_drop_soundtrack(
    total_duration: float,
    cut_cues: list[float],
    breakdown_start: float = 5.2,
    drop_time: float = 10.4,
    outro_start: float = 22.4,
) -> np.ndarray:
    """Fallback stereo synth track when no external --music is provided."""
    n = int(SR * total_duration)
    t = np.linspace(0.0, total_duration, n, endpoint=False, dtype=np.float64)
    rng = np.random.default_rng(88)
    bpm = 142.0
    bps = bpm / 60.0
    beat_pos = t * bps
    beat_phase = beat_pos % 1.0
    bar_idx = (beat_pos.astype(int) // 4) % 4
    roots = np.array([38.89, 30.87, 34.65, 29.14])[bar_idx]
    p1 = 2.0 * np.pi * np.cumsum(roots) / SR
    kick_pitch = 42.0 + 105.0 * np.exp(-beat_phase * 25.0)
    kick = np.sin(2.0 * np.pi * np.cumsum(kick_pitch) / SR) * np.exp(-beat_phase * 7.0)
    sub_808 = np.tanh(2.8 * np.sin(p1)) * (0.48 + 0.52 * np.exp(-beat_phase * 3.6))
    is_snare = ((beat_pos.astype(int) % 2) == 1).astype(np.float64)
    snare = rng.normal(0.0, 0.35, n) * np.exp(-beat_phase * 22.0) * is_snare
    drop_m = ((t >= drop_time) & (t < outro_start)).astype(np.float64)
    mono = ((0.55 * sub_808 + 0.40 * kick + 0.25 * snare) * np.where(drop_m > 0, 1.0, 0.45) * 0.65).astype(np.float32)
    return np.stack([mono, mono], axis=1)


def build_final_mmv_audio(
    output_aac: Path,
    work_dir: Path,
    ffmpeg_exe: str,
    total_duration: float,
    cut_cues: list[float],
    voice_cues: list[dict] | None = None,
    breakdown_start: float = 5.5,
    drop_time: float = 21.6,
    outro_start: float = 34.4,
    external_music: Path | None = None,
) -> tuple[Path, list[dict]]:
    """
    Build stereo MMV audio track and return `(output_aac, synced_popups)` where
    each popup matches the exact Edge-TTS WordBoundary timestamps of `voice_cues`.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    output_aac.parent.mkdir(parents=True, exist_ok=True)

    if external_music and external_music.exists():
        music = load_external_music_stereo(external_music, total_duration, ffmpeg_exe)
    else:
        music = build_mmv_drop_soundtrack(
            total_duration=total_duration,
            cut_cues=cut_cues,
            breakdown_start=breakdown_start,
            drop_time=drop_time,
            outro_start=outro_start,
        )

    synced_popups: list[dict] = []

    if voice_cues:
        for idx, vc in enumerate(voice_cues):
            cue_pcm, words = synthesize_timed_bass_phrase(
                text=vc["text"],
                work_dir=work_dir,
                ffmpeg_exe=ffmpeg_exe,
                voice=vc.get("voice", "en-US-AndrewMultilingualNeural"),
                pitch=vc.get("pitch", "-16Hz"),
                rate=vc.get("rate", "+4%"),
                tag=f"cue_{idx}",
            )
            start_sec = float(vc["start_sec"])
            gain = float(vc.get("gain", 0.52))
            duck_lvl = float(vc.get("duck", 0.80))

            start_idx = int(start_sec * SR)
            end_idx = min(len(music), start_idx + len(cue_pcm))
            if end_idx > start_idx:
                seg_len = end_idx - start_idx
                duck = np.ones(seg_len, dtype=np.float32) * duck_lvl
                fade = min(4000, seg_len // 4)
                if fade > 0:
                    duck[:fade] = np.linspace(1.0, duck_lvl, fade)
                    duck[-fade:] = np.linspace(duck_lvl, 1.0, fade)
                music[start_idx:end_idx] = (
                    music[start_idx:end_idx] * duck[:, None]
                    + cue_pcm[:seg_len] * gain
                )

            # Map exact WordBoundary offsets to global timeline + optional display replacements
            replace_map = {k.upper(): v for k, v in vc.get("word_map", {}).items()}
            hold_last = float(vc.get("hold_last_sec", 0.18))
            for w_idx, w in enumerate(words):
                raw_w = w["word"].strip()
                clean_key = raw_w.strip(".,!?").upper()
                disp = replace_map.get(clean_key, raw_w.upper())
                w_start = start_sec + w["start"]
                if w_idx < len(words) - 1:
                    w_end = max(w_start + 0.14, start_sec + words[w_idx + 1]["start"])
                else:
                    w_end = start_sec + w["end"] + hold_last
                synced_popups.append({
                    "word": disp,
                    "start": round(w_start, 3),
                    "end": round(min(total_duration - 0.10, w_end), 3),
                })

    mix_wav = work_dir / "mmv_mix.wav"
    pcm16 = np.int16(np.clip(music, -0.98, 0.98) * 32767)
    with wave.open(str(mix_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm16.tobytes())

    cmd = [
        ffmpeg_exe, "-y",
        "-i", str(mix_wav.resolve().as_posix()),
        "-af", "alimiter=limit=0.96",
        "-c:a", "aac",
        "-b:a", "256k",
        str(output_aac.resolve().as_posix()),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Stereo AAC encode failed: {res.stderr[-300:]}")
    return output_aac, synced_popups

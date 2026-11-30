"""
Video Composer — High-Speed Video Rendering with FFmpeg.
Combines background footage/images, audio voiceover, and styled ASS subtitles.
"""
import subprocess
from pathlib import Path
import imageio_ffmpeg
from moviepy import AudioFileClip
from config import VIDEO_WIDTH, VIDEO_HEIGHT, FPS, OUTPUT_DIR, TEMP_DIR, BASE_DIR
from subtitle_renderer import create_ass_subtitles


def _get_audio_duration(audio_path: Path) -> float:
    """Get exact duration of audio in seconds."""
    audio = AudioFileClip(str(audio_path))
    dur = audio.duration
    audio.close()
    return dur


def compose_final_video(
    audio_path: Path,
    subtitle_path: Path,
    footage_paths: list[Path],
    output_filename: str = "output_short",
) -> Path:
    """
    Lightning-fast video composition:
    1. Prepare background sequence (images or video clips)
    2. Create styled ASS subtitles
    3. Render full video with FFmpeg in a few seconds
    """
    print("\n🎬 Composing final video with FFmpeg...")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

    total_duration = _get_audio_duration(audio_path)
    print(f"   Audio duration: {total_duration:.1f}s")

    # 1. Create ASS subtitles
    ass_path = TEMP_DIR / "subtitles.ass"
    create_ass_subtitles(subtitle_path, ass_path)

    # 2. Build background playlist for FFmpeg concat demuxer
    concat_txt = TEMP_DIR / "bg_concat.txt"

    num_clips = max(1, len(footage_paths))
    clip_dur = max(4.0, total_duration / num_clips)

    lines = []
    accumulated = 0.0
    while accumulated < total_duration:
        for p in footage_paths:
            if accumulated >= total_duration:
                break
            abs_posix = p.resolve().as_posix()
            lines.append(f"file '{abs_posix}'")
            this_dur = min(clip_dur, total_duration - accumulated)
            lines.append(f"duration {this_dur:.2f}")
            accumulated += this_dur

    if footage_paths:
        last_posix = footage_paths[-1].resolve().as_posix()
        lines.append(f"file '{last_posix}'")

    concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. Output file path
    output_path = OUTPUT_DIR / f"{output_filename}.mp4"
    rel_ass = ass_path.relative_to(BASE_DIR).as_posix()
    rel_concat = concat_txt.relative_to(BASE_DIR).as_posix()

    print(f"   Rendering to {output_path.name}...")

    # Filter graph: Scale and crop to 1080x1920 (9:16), then burn ASS subtitles
    vf = (
        f"fps={FPS},"
        f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT},"
        f"setsar=1,"
        f"ass=filename={rel_ass}"
    )

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", rel_concat,
        "-i", str(audio_path.resolve().as_posix()),
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-c:a", "aac",
        "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-shortest",
        str(output_path),
    ]

    res = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True)
    if res.returncode != 0:
        print(f"❌ FFmpeg error: {res.stderr[-500:]}")
        raise RuntimeError("FFmpeg video rendering failed")

    print(f"✅ Final video saved: {output_path}")
    print(f"   Duration: {total_duration:.1f}s")
    return output_path


if __name__ == "__main__":
    audio_p = TEMP_DIR / "narration.mp3"
    sub_p = TEMP_DIR / "narration.srt"
    footage_dir = TEMP_DIR / "footage"

    if audio_p.exists() and sub_p.exists():
        footage = sorted(footage_dir.glob("*.png")) + sorted(footage_dir.glob("*.mp4"))
        compose_final_video(audio_p, sub_p, footage, "test_fast_video")
    else:
        print("Run main.py first.")

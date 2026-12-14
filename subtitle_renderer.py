"""
Subtitle Renderer — Converts SRT/timing data into styled ASS subtitles for high-speed FFmpeg rendering.
"""
import re
from pathlib import Path
from config import (
    VIDEO_WIDTH,
    VIDEO_HEIGHT,
    SUBTITLE_FONT_NAME,
    SUBTITLE_FONT_SIZE,
    SUBTITLE_PRIMARY_COLOR,
    SUBTITLE_OUTLINE_COLOR,
    SUBTITLE_OUTLINE_WIDTH,
    SUBTITLE_SHADOW_DEPTH,
    SUBTITLE_MARGIN_V,
    SUBTITLE_WORDS_PER_GROUP,
    SUBTITLE_UPPERCASE,
    TEMP_DIR,
)


def _to_ass_time(ts: str) -> str:
    """Convert HH:MM:SS,mmm or HH:MM:SS.mmm to H:MM:SS.cs (ASS format)."""
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    h = int(parts[0])
    m = parts[1]
    s = f"{float(parts[2]):05.2f}"
    return f"{h}:{m}:{s}"


def create_ass_subtitles(
    srt_path: Path,
    output_path: Path = None,
    title_hook: str | None = None,
) -> Path:
    """
    Parse an SRT file and generate a styled .ass subtitle file.
    Groups words into punchy short phrases with high-contrast outlines.
    Optionally renders a glowing opening title hook in the first 2.6 seconds.
    """
    if output_path is None:
        output_path = TEMP_DIR / "subtitles.ass"

    content = srt_path.read_text(encoding="utf-8")
    pattern = r"(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*\r?\n(.+?)(?=\r?\n\r?\n|\Z)"
    matches = list(re.finditer(pattern, content, re.DOTALL))

    entries = []
    for m in matches:
        start_str, end_str, text = m.groups()
        clean = text.strip().replace("\r", "").replace("\n", " ")
        if clean:
            entries.append({"start": start_str, "end": end_str, "text": clean})

    # Group words into short phrases (e.g., 2-3 words per line)
    groups = []
    for i in range(0, len(entries), SUBTITLE_WORDS_PER_GROUP):
        chunk = entries[i : i + SUBTITLE_WORDS_PER_GROUP]
        if chunk:
            phrase = " ".join(c["text"] for c in chunk)
            if SUBTITLE_UPPERCASE:
                phrase = phrase.upper()
            groups.append({
                "start": _to_ass_time(chunk[0]["start"]),
                "end": _to_ass_time(chunk[-1]["end"]),
                "text": phrase,
            })

    # Build ASS file content
    ass_template = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{SUBTITLE_FONT_NAME},{SUBTITLE_FONT_SIZE},{SUBTITLE_PRIMARY_COLOR},&H000000FF,{SUBTITLE_OUTLINE_COLOR},&H80000000,-1,0,0,0,100,100,2,0,1,{SUBTITLE_OUTLINE_WIDTH},{SUBTITLE_SHADOW_DEPTH},2,40,40,{SUBTITLE_MARGIN_V},1
Style: TitleHook,Impact,82,&H0000D7FF,&H000000FF,&H00000000,&HC0000000,-1,0,0,0,100,100,3,0,1,6,3,8,40,40,180,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    if title_hook:
        safe_title = title_hook.upper().replace("\n", r"\N")
        ass_template += f"Dialogue: 1,0:00:00.00,0:00:02.60,TitleHook,,0,0,0,,{{\\fad(120,250)}}{safe_title}\n"

    for g in groups:
        ass_template += f"Dialogue: 0,{g['start']},{g['end']},Default,,0,0,0,,{g['text']}\n"

    output_path.write_text(ass_template, encoding="utf-8")
    print(f"✅ Created ASS subtitles ({len(groups)} phrases): {output_path}")
    return output_path


if __name__ == "__main__":
    test_srt = TEMP_DIR / "narration.srt"
    if test_srt.exists():
        create_ass_subtitles(test_srt)
    else:
        print("No SRT found in temp/")

import imageio_ffmpeg
import subprocess
from pathlib import Path
import re

ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

srt_path = Path("temp/narration.srt")
ass_path = Path("temp/subtitles.ass")

content = srt_path.read_text(encoding="utf-8")
pattern = r"(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*\r?\n(.+?)(?=\r?\n\r?\n|\Z)"
matches = re.finditer(pattern, content, re.DOTALL)

entries = []
for m in matches:
    start_str, end_str, text = m.groups()
    entries.append({"start": start_str, "end": end_str, "text": text.strip()})

def to_ass_time(ts: str) -> str:
    # 00:00:01,234 -> 0:00:01.23
    ts = ts.replace(",", ".")
    parts = ts.split(":")
    h = int(parts[0])
    m = parts[1]
    s = f"{float(parts[2]):05.2f}"
    return f"{h}:{m}:{s}"

# Group into 3 words
groups = []
for i in range(0, len(entries), 3):
    chunk = entries[i:i+3]
    if chunk:
        groups.append({
            "start": to_ass_time(chunk[0]["start"]),
            "end": to_ass_time(chunk[-1]["end"]),
            "text": " ".join(c["text"] for c in chunk).upper()
        })

ass_content = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,70,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,6,2,2,40,40,450,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
for g in groups:
    ass_content += f"Dialogue: 0,{g['start']},{g['end']},Default,,0,0,0,,{g['text']}\n"

ass_path.write_text(ass_content, encoding="utf-8")
print(f"Generated {ass_path} with {len(groups)} dialogues")


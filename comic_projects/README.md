# 🎬 Comic Video Generator

**Automatically generate cinematic YouTube Shorts from ANY comic book.**

Takes comic page images → AI analyzes panels, extracts dialogue, picks the best scenes → generates narration → renders a 9:16 vertical video with camera movements, voiceover, subtitles, and sound design.

## 🚀 Quick Start

### 1. Import your comic
```bash
# From a CBZ/ZIP archive
python comic_importer.py --source "my_comic.cbz" --name "Spider_Man_vs_Venom"

# From a PDF
python comic_importer.py --source "batman.pdf" --name "Batman_Year_One"

# From a folder of images
python comic_importer.py --source "./comic_pages/" --name "X_Men_Dark_Phoenix"
```

### 2. Generate the video
```bash
python comic_director.py \
  --project "Spider_Man_vs_Venom" \
  --story "Spider-Man battles Venom in a brutal showdown" \
  --panels "comic_projects/Spider_Man_vs_Venom/panels"
```

### 3. Find your video
```
output/Spider_Man_vs_Venom.mp4
```

## 📋 How It Works

```
Comic Pages → [Gemini Vision AI] → Panel Detection & Dialogue Extraction
                                            ↓
                                    Scene Selection (narrative arc)
                                            ↓
                                    Narration Script Generation
                                            ↓
                              Camera Motion Map (traversal beats)
                                            ↓
                    [Edge-TTS Voice] + [FFmpeg Render] + [Sound Design]
                                            ↓
                                   Final 9:16 YouTube Short
```

### The 4-Phase AI Pipeline

| Phase | What It Does | AI Model |
|-------|-------------|----------|
| **1. Analyze Pages** | Sends each page to Gemini Vision → detects panels, bounding boxes, dialogue, intensity | Gemini Vision |
| **2. Select Beats** | AI picks the 7 best panels following a narrative arc (hook→climax→conclusion) | Gemini Text |
| **3. Generate Script** | Writes a 130-145 word narration script matched to the visual beats | Gemini Text |
| **4. Build Traversal** | Converts AI selections into camera motion maps with ROI validation | Local |

### Camera Motion Types
- **hpan** — Horizontal pan (left→right) for wide panels
- **hpan_reverse** — Horizontal pan (right→left) for reverse reveals
- **vpan** — Vertical pan (top→bottom) for tall panels
- **push_in** — Dramatic zoom-in for close-ups and climax moments
- **pull_back** — Zoom-out for establishing shots and reveals

## 📁 Project Structure

```
video-gen/
├── comic_director.py      # Master pipeline — orchestrates everything
├── comic_analyzer.py      # Gemini Vision AI analysis engine
├── comic_importer.py      # Import CBZ/CBR/PDF/images into projects
├── cinematic_traversal.py # FFmpeg camera motion engine
├── panel_extractor.py     # Panel ROI extraction utilities
├── config.py              # API keys, paths, constants
├── .env                   # GEMINI_API_KEY (create this!)
├── comic_projects/        # Your imported comic projects
│   └── <project_name>/
│       ├── panels/        # Comic page images
│       ├── auto_analysis.json  # Cached AI analysis
│       └── ...
├── output/                # Rendered videos
└── temp/                  # Working files
```

## ⚙️ Setup

### Requirements
- Python 3.10+
- FFmpeg (bundled via imageio-ffmpeg)
- Gemini API key

### Install
```bash
python -m venv venv
venv\Scripts\activate   # Windows
# source venv/bin/activate  # Linux/Mac

pip install pillow numpy edge-tts google-genai imageio-ffmpeg opencv-python-headless moviepy
```

### API Key
Create a `.env` file:
```
GEMINI_API_KEY=your_api_key_here
```

Get a free key at [Google AI Studio](https://aistudio.google.com/apikey).

## 🎯 Video Specs

| Property | Value |
|----------|-------|
| Resolution | 1080×1920 (9:16 vertical) |
| Frame Rate | 30 FPS |
| Duration | 50-59 seconds |
| Voice | en-US-ChristopherNeural (+12% speed) |
| Subtitles | Bold yellow, 70pt, 5px black outline |
| Codec | H.264 + AAC |
| Format | MP4 (YouTube Shorts ready) |

## 🔄 Supported Comic Formats

| Format | Extension | Requirement |
|--------|-----------|-------------|
| CBZ (Comic Book ZIP) | `.cbz`, `.zip` | Built-in |
| CBR (Comic Book RAR) | `.cbr`, `.rar` | Requires `unrar` or `7z` |
| PDF | `.pdf` | Requires `PyMuPDF` or `pdf2image` |
| Images | `.jpg`, `.png`, `.webp` | Built-in |

## 💡 Tips

- **Better results with more context**: Give a detailed `--story` description including character names, the event, and what happens.
- **Re-runs are fast**: Phase 1 (Vision AI) is cached. Delete `pages_analysis.json` to force re-analysis.
- **Adjust beat count**: The pipeline defaults to 7 beats. Edit `num_beats` in `comic_analyzer.py` for more/fewer shots.
- **Custom scripts**: Use `--script script.txt` to provide your own narration instead of AI-generated.

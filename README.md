# 🎬 Viral Shorts Video Generator

Fully automated pipeline to create **"Did You Know" / fact-based short-form videos** for YouTube Shorts, Instagram Reels, and TikTok.

**Input:** A topic (e.g., "The Strange Story Behind Coffee")  
**Output:** A ready-to-upload 9:16 vertical video with AI voiceover, stock footage, and animated subtitles.

## 🚀 Quick Start

### 1. Setup

```bash
# Activate virtual environment
# Windows:
.\venv\Scripts\activate

# Install dependencies (already done if you cloned fresh)
pip install -r requirements.txt
```

### 2. Configure API Keys

Copy `.env.example` to `.env` and add your keys:

```bash
copy .env.example .env
```

Then edit `.env`:
```
GEMINI_API_KEY=your_key_here    # Free: https://aistudio.google.com/apikey
PEXELS_API_KEY=your_key_here    # Free: https://www.pexels.com/api/
```

### 3. Generate a Video!

```bash
python main.py "The Strange Story Behind Coffee"
```

More examples:
```bash
python main.py "Why Do Cats Purr?"
python main.py "The Dark History of Chocolate"
python main.py "How Did Humans Discover Fire?"
python main.py "Why Is the Sky Blue?"
```

The final video will be saved in the `output/` folder.

## 📁 Project Structure

```
video-gen/
├── main.py                 # 🎯 Main entry point
├── config.py               # ⚙️  All settings and configuration
├── script_generator.py     # 📝 AI script generation (Gemini)
├── voice_generator.py      # 🎤 Text-to-speech (Edge TTS)
├── footage_downloader.py   # 🎥 Stock footage (Pexels API)
├── subtitle_renderer.py    # 💬 Animated subtitle overlays
├── video_composer.py       # 🎬 Final video assembly
├── requirements.txt        # 📦 Python dependencies
├── .env.example            # 🔑 API key template
├── .gitignore
├── fonts/                  # 🔤 Custom fonts (optional)
├── temp/                   # 🗂️  Temporary files (auto-cleaned)
├── output/                 # 📁 Final videos
└── venv/                   # 🐍 Virtual environment
```

## ⚙️ Customization

Edit `config.py` to customize:
- **Voice**: Change `TTS_VOICE` (see [Edge TTS voices](https://speech.platform.bing.com/consumer/speech/synthesize/readaloud/voices/list?trustedclienttoken=6A5AA1D4EAFF4E9FB37E23D68491D6F4))
- **Subtitles**: Font size, colors, highlight color, position
- **Video**: Resolution, FPS, target duration
- **Script**: Modify the AI prompt template

## 🛠️ Tech Stack (All Free!)

| Component | Tool |
|-----------|------|
| Script | Gemini 2.0 Flash API |
| Voice | Edge TTS (Microsoft) |
| Footage | Pexels API |
| Video | MoviePy + FFmpeg |
| Subtitles | Pillow + MoviePy |

## 📋 Requirements

- Python 3.10+
- FFmpeg (installed via `winget install Gyan.FFmpeg`)
- Internet connection (for API calls)


# Project Handoff Guide — `video-gen` & `mmv_lab`

> **Purpose:** Complete context and technical handoff for continuing work on another device. Every file path, symbol name, setting, and output metric below reflects the verified state of the workspace.

---

## 1. Workspace & Environment

- **Repo Root:** `c:\Users\nagis\OneDrive\Documents\experiments\video-gen`
- **Git Remote:** `origin` → `https://github.com/Pro-Dragon/video-gen.git` (branch `master`)
- **Python Environment:** `venv/` (Python `3.14.6`)
  - Packages: `edge-tts`, `moviepy`, `Pillow`, `requests`, `google-genai`, `python-dotenv`, `numpy`, `imageio-ffmpeg` (bundled FFmpeg `v9.0.2`), `opencv-python-headless`
- **Environment Secrets (`.env`):** Gitignored; contains `9` Gemini API keys (`GEMINI_API_KEY`, `GEMINI_API_KEY_2..9`, `PIXABAY_KEYS_COUNT: 0`). Copy `.env` manually when moving devices.

> [!IMPORTANT]
> **Before switching devices:**
> 1. Local code changes (`mmv_lab/`, `gemini_client.py`, and updates to `comic_director.py`, `cinematic_traversal.py`, `comic_analyzer.py`, `config.py`, `script_generator.py`, `subtitle_renderer.py`, `.env.example`) are **uncommitted** on `master`.
> 2. `.gitignore` excludes `output/`, `temp/`, `*.mp4`, `*.wav`, `*.mp3`, `*.aac`, `.env`, `venv/`, and `comic_projects/*/`.
> 3. The uploaded reference audio track (`DEFAULT_SONG4_PATH` in `mmv_lab/mmv_director.py`) currently points to this machine's conversation upload path:
>    `C:\Users\nagis\.gemini\antigravity\brain\51b132ae-1c9e-4865-89e8-864dc6b3badc\.user_uploaded\media_1796212787076_96f7a6ea.mpeg`
>    Copy that audio file into the workspace (or pass `--music <new_path>`) on the other device.

---

## 2. Two Separate Pipelines (Do Not Mix)

We intentionally kept the narration Shorts pipeline untouched while building the experimental Manga Music Video (MMV) engine separately:

### A. Comic Narration Shorts Pipeline (`comic_director.py`)
- Multi-key Gemini Vision failover (`config.py`, `gemini_client.py`, `comic_analyzer.py`) across `["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash"]`.
- `10`-beat camera traversal (`cinematic_traversal.py`), Edge-TTS narration + `--bass` chest-EQ + `132 BPM` phonk synth bed, and crisp ASS subtitles (`subtitle_renderer.py`).
- **Completed Narration Outputs in `output/`:**
  - `smoke_test.mp4` (`0.12 MB`)
  - `Secret_Wars_Doom_vs_Thanos.mp4` (`18.68 MB`, `58.83s`)
  - `Sentry_Rips_Ares_In_Half.mp4` (`15.08 MB`, `59.86s`)
  - `Black_Clover_Zora_vs_Lucifero.mp4` (`16.84 MB`, `59.63s`, `1080x1920 @ 30fps`) — rendered with `--style peak --bass --pitch="-12Hz" --title "ZORA VS LUCIFERO"`.

### B. Experimental MMV Lab (`mmv_lab/`)
Standalone `1080x1920 @ 30 fps` OpenCV + NumPy + Pillow + FFmpeg frame-piped engine designed for After-Effects / Alight-Motion style manga edits:

1. **`mmv_lab/effects.py`**
   - **2.5D Depth & Elevation:** `build_25d_layers` separates foreground ink/character silhouettes (feathered `uint8` mask) from blurred atmospheric backgrounds (`0.78x` brightness), warped with `_perspective_camera_matrix` (`cv2.warpPerspective` 3D pitch/yaw/roll) at independent parallax speeds + subtle floating bob.
   - **Manga Grading & Colorization:** `stylize_manga_source` supports `violet_trap` (electric purple Counter Trap aura), `lucifero_crimson` (cold silver + crimson shadow), `cyan_dark`, `warm_dark`, and `vivid_slate`.
   - **World-Locked Eye/Clash Flares:** `paint_world_flares` draws pulsing radial glows + horizontal anamorphic lens streaks locked to exact panel pixel coordinates.
   - **Hair/Cape Wind Animation:** `_apply_hair_wind_warp` displaces hair/cape regions using a feathered sinusoidal `cv2.remap` field (`wind_rect`).
   - **Transitions & Split-Screens:** `render_split_faceoff_frame` (dual sliding character panels with glowing manga divider), `_double_exposure_ghost` (RGB split ghost flash), `_directional_blur`, `_radial_zoom_blur`, `_chromatic_aberration`, B&W invert flashes, heartbeat kick zoom pulses, floating bokeh embers (`render_embers_overlay`), and animated film grain (`build_grain_bank`).
   - **Typography (`C:\Windows\Fonts\impact.ttf` & `ariblk.ttf`):** `build_intro_title_card`, `build_popup_word_card`, `build_watermark_badge`.

2. **`mmv_lab/audio_engine.py`**
   - `load_external_music_stereo`: decodes external music to `44.1 kHz` stereo float32.
   - `synthesize_timed_bass_phrase`: synthesizes deep Edge-TTS phrases with `boundary="WordBoundary"` timings and chest-bass EQ (`equalizer=f=95`, `bass=g=5`, `acompressor`, `aecho`).
   - `build_final_mmv_audio`: mixes subtle voice cues onto full-stereo music with smooth volume ducking (`duck`) and returns exact global word timestamps (`synced_popups`) for 1:1 text-to-voice lock.

3. **`mmv_lab/mmv_director.py`**
   - **`song4_mc_elevation_preset()`** (`26` shots, `39.43s`, `pulse_bpm=93.8`): Choreography synced to Song 4 (`WhatsApp_Audio_2026-12-02_at_17.28.16.mpeg`):
     - `0.00s–5.50s`: Intro dialogue + sub hits (`0.80s`, `2.45s`, `4.55s`) — Lucifero crimson-eye close-up → demonic entity (`-5.5°` pitch) → Giant Black Bull → gravity explosion.
     - `5.50s–8.60s` (`Shot 5`): Lucifero enters the battlefield with slow Aizen-style voiceover (`en-US-ChristopherNeural`, `pitch="-22Hz"`, `rate="-26%"`, `gain=0.55`, `duck=0.62`) + synced text `"ALL OF UR HEADS ARE TOO HIGH"`.
     - `8.60s–21.60s`: Zora & Secre `violet_trap` Counter Trap × Sealing Magic → wide `page_007.png` top clash (`Shot 9`, `13.75s–15.95s`) → Zora **full face** (`page_006.png`) zoom-out with hair wind motion (`Shot 10`, `15.95s–18.40s`) → Lucifero vs. Zora full-face split-screen (`Shot 11`, `18.40s–20.40s`) → clash core buildup.
     - `21.60s–34.40s`: Soaring choir peak with rapid `0.60s–1.65s` facial & action cuts (Lucifero, Zora, Nacht, Yami, Yuno, Asta, Yami vs. Asta split-screen, Zora zoom-out with hair wind, full colored spread).
     - `34.40s–39.43s`: `0.45s` blackout → Lucifero crimson-eyed glare (`Shot 25`) with slow voiceover (`pitch="-23Hz"`, `rate="-28%"`, `gain=0.55`, `duck=0.62`) + synced text `"I ACKNOWLEDGE U PEASANT"` → `38.65s` sub-boom invert punch (`Shot 26`).

---

## 3. Panels & Uploaded Media Inventory

- **Black Clover Panels (`comic_projects/Black_Clover_Zora_vs_Lucifero/panels/`):**
  - `page_001.png` (`708x1000`), `page_002.png` (`2750x2048`), `page_003.png` (`723x705`), `page_004.png` (`1206x1312`), `page_005.png` (`942x815`), `page_006.png` (`712x659`), `page_007.png` (`1095x1600`), `page_008.jpg` (`1045x765`), plus cached `pages_analysis.json`.
- **4 Uploaded MC Elevation Tracks (analyzed earlier):**
  1. `media_1796212745515_9265e44c.mpeg` (`36.99s`, `93.8 BPM`) — Chant + `24.0s` bass drop.
  2. `media_1796212759818_a30cca75.mpeg` (`46.40s`, `130.4 BPM`) — *Take It Easy* × Phonk (`33.0s` drop).
  3. `media_1796212773395_0ba64437.mpeg` (`35.93s`, `83.3 BPM`) — Tamil mass brass (`22.0s` chorus).
  4. `media_1796212787076_96f7a6ea.mpeg` (`39.43s`, `93.8 BPM`) — **Selected BGM (Song 4):** Telugu mission dialogue → ethereal choir → `21.60s` MC elevation peak → `34.40s` drop-off → `38.65s` final boom.
- **Voice Reference Sample:** `media_1796238862475_db803562.mpeg` (`30.89s`) — Aizen Japanese baritone reference (used to calibrate slow calm `-22Hz`/`-28%` `en-US-ChristopherNeural` delivery).

---

## 4. Output Progression in `output/`

| File | Size | Summary |
| :--- | :--- | :--- |
| `EXP_Black_Clover_MMV.mp4` | `21.21 MB` | v1: 24s synth phonk drop, thick CRT bezel, 2D whip-pans |
| `EXP_Black_Clover_MMV_v2.mp4` | `90.61 MB` | v2: 2.5D parallax, 3D elevation, world-locked flares, embers |
| `EXP_Black_Clover_MMV_v3.mp4` | `63.22 MB` | v3: `violet_trap` colorization, split-screen face-offs, RGB ghosts |
| `EXP_Black_Clover_MMV_v4.mp4` | `41.55 MB` | v4: Song 4 stereo sync (`39.43s`), `CRF 22`, zero-lag text |
| `EXP_Black_Clover_MMV_v5.mp4` | `50.67 MB` | v5: Fixed `00:14` shot (`page_007` top clash) & fast word popups |
| `EXP_Black_Clover_MMV_v6.mp4` | `50.83 MB` | v6: Added `WordBoundary`-synced bass voice + `koushikedixxxx` tag |
| **`EXP_Black_Clover_MMV_v7.mp4`** | **`50.93 MB`** | **Latest verified render:** Slow `-26%`/`-28%` Aizen-style voice with `0.62x` music ducking, full Zora face zoom-out + hair wind animation (`15–19s`, `31.4s`), `koushikedixxxx` watermark |

---

## 5. Immediate Next Steps (Pending from Last Session)

1. **Change Watermark to `levix`:**
   - In `mmv_lab/mmv_director.py`, update `watermark: str | None = "koushikedixxxx"` (line ~804) and `--tag` default `"koushikedixxxx"` (line ~1052) to `"levix"`.
2. **Re-render Final Video:**
   ```powershell
   .\venv\Scripts\python.exe -u mmv_lab\mmv_director.py --preset song4_mc_elevation --tag "levix" --music "<path_to_song4_on_new_device>" --output "output\EXP_Black_Clover_MMV_v8.mp4"
   ```
   *(If voice tone still needs adjustment, tweak `voice_cues` in `song4_mc_elevation_preset()`, or replace `synthesize_timed_bass_phrase` with a voice-cloned/dubbed clip.)*
3. **Commit & Push to `origin/master`:**
   - Stage code changes (`git add .env.example cinematic_traversal.py comic_analyzer.py comic_director.py config.py script_generator.py subtitle_renderer.py gemini_client.py mmv_lab/ HANDOFF_README.md`).
   - Since `output/` and `*.mp4` are in `.gitignore`, force-add only the chosen output video(s) under `100 MB` (`git add -f output/EXP_Black_Clover_MMV_v8.mp4`), commit, and `git push origin master`. *(Never commit `.env` or `venv/`.)*

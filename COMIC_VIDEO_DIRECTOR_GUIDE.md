# CINEMATIC COMIC EXPLANATION VIDEO DIRECTOR
## Comprehensive Master Guide & Production Pipeline Specification

This document is the permanent production specification and operational manual for creating cinematic comic-book explanation vertical videos (YouTube Shorts, Instagram Reels, TikTok) in this workspace.

---

## 1. CORE PHILOSOPHY & OBJECTIVE

The objective of this pipeline is **NOT** to generate generic AI cartoon animations or static PowerPoint-style slideshows.

Instead, top-performing comic channels (*Comics Explained*, *Dopespill*, *Variant Comics*) achieve millions of views by taking **authentic comic-book illustrations** and transforming them into dynamic, cinematic vertical narratives through:
1. **Preserving Original Artwork**: Honoring the original pencils, inks, colors, character anatomy, and dialogue balloons drawn by comic masters (e.g., Esad Ribić, Jack Kirby, Jim Lee).
2. **Cinematic 9:16 Reframing**: Using **ambient Gaussian-blurred backdrops** to adapt wide horizontal comic panels and full splash pages into vertical 1080×1920 without cropping out crucial speech bubbles or character expressions.
3. **Narration-Driven Visual Pacing**: Synchronizing camera reframing, hard cuts, and punch-ins to spoken revelations and dramatic plot twists.
4. **Viral Subtitle Design**: High-contrast, bold yellow typography (`Arial Black` / `Impact`), thick black outlines, positioned in the lower third with 2–3 words per flash.
5. **Dramatic Voiceover Delivery**: Authoritative, engaging storytelling delivery with calibrated pacing.

---

## 2. TECHNICAL SPECIFICATIONS

| Parameter | Specification | Notes |
| :--- | :--- | :--- |
| **Aspect Ratio** | `9:16` Vertical | Standard for YouTube Shorts, IG Reels, TikTok |
| **Resolution** | `1080 × 1920` px | High-definition vertical canvas |
| **Frame Rate** | `30 FPS` | Smooth playback; ensures constant PTS for subtitle rendering |
| **Duration Target** | `55 – 59 seconds` | Optimal for YouTube Shorts (strictly under 60 seconds) |
| **Script Word Count** | `135 – 145 words` | At `+12%` speech rate, 140 words hits exactly 58.5s |
| **Voice Model** | `en-US-ChristopherNeural` | Edge-TTS; deep, confident, cinematic male narrator |
| **Speech Rate** | `+12%` | Energetic, engaging storytelling tempo |
| **Subtitle Font** | `Arial Black` | Bold, legible on mobile devices |
| **Subtitle Size** | `70 pt` | Large and readable without obstructing character faces |
| **Subtitle Color** | `&H0000FFFF` (Yellow) | Pure yellow fill in ASS BGR format |
| **Subtitle Outline** | `&H00000000` (Black, 5px) | 5px stroke + 2px soft shadow for maximum contrast |
| **Subtitle Position** | Lower Third (`MarginV = 450`) | Clear of YouTube Shorts overlay UI |
| **Rendering Engine** | FFmpeg 1-Pass Concat | Sub-15s compile time using `libx264` (`preset=veryfast`) |

---

## 3. STORYTELLING & SCRIPT STRUCTURE

Every script must follow a 6-phase narrative arc engineered to capture immediate retention and sustain viewer engagement to the final second:

```
[00s - 05s]  A. HOOK: Shocking opening statement or impossible question
[05s - 15s]  B. CONTEXT: Establish the stakes, godlike powers, or battleground
[15s - 30s]  C. DEVELOPMENT: Escalating confrontation or dialogue standoff
[30s - 42s]  D. CONFLICT: The fatal mistake, challenge, or turning point
[42s - 52s]  E. CLIMAX: The brutal/epic payoff (peak visual artwork)
[52s - 59s]  F. CONCLUSION: The cold final line, consequence, or lasting legacy
```

### Voice Pacing Guidelines
- **Hook (0–5s)**: High curiosity, deliberate hook delivery.
- **Context (5–15s)**: Controlled, conversational, setting the stage.
- **Standoff (15–30s)**: Tense, emphasizing character dialogue with natural pauses.
- **Conflict & Turn (30–42s)**: Accelerating momentum; dramatic shift.
- **Climax (42–52s)**: Heavy, emphatic delivery matching the visual punch.
- **Conclusion (52–59s)**: Cold, chilling, memorable drop.

---

## 4. ARTWORK PRESERVATION & 9:16 FRAMING

Standard comic panels are horizontal (16:9 or 4:3). Directly cropping them to 9:16 destroys the art and cuts off dialogue. 

### The Ambient Blur Technique
1. Take the original comic panel.
2. Scale a duplicate of the panel to fill the entire 1080×1920 canvas (`force_original_aspect_ratio=increase`, cropped).
3. Apply a heavy Gaussian blur (`radius=25 to 30`) and slight dimming (`brightness=0.85`) to the background.
4. Scale the original panel to fit within the 1080 width cleanly (`width=1080`, proportional height).
5. Paste the sharp panel centered over the blurred background, framed with a subtle 2px border or drop shadow.
6. **Result**: The entire original illustration is 100% visible, dialogue bubbles remain completely readable, and the vertical screen is visually full, vibrant, and cinematic.

```
┌─────────────────────────────────┐
│     [Blurred Panel Ambient]     │
│                                 │
│ ┌─────────────────────────────┐ │
│ │                             │ │
│ │    SHARP COMIC PANEL        │ │
│ │  (100% visible, no crop)    │ │
│ │                             │ │
│ └─────────────────────────────┘ │
│                                 │
│       [BOLD YELLOW CAPTION]     │
│     [Blurred Panel Ambient]     │
└─────────────────────────────────┘
```

---

## 5. BUTTERY-SMOOTH CAMERA MOTION (ZERO JITTER FORMULA)

Standard FFmpeg `zoompan` contains a notorious sub-pixel precision truncation limitation (FFmpeg Bug #4298) that causes slow zooms and pans to shake, tremble, or stutter as pixel coordinates round unevenly between whole integers.

To eliminate camera shakiness and achieve fluid, high-end Ken Burns motion:
1. **4K Canvas Pre-Scaling (`scale=4320:7680`)**:
   Scale the static vertical panel up to $4\times$ resolution before applying motion. Because coordinates operate on a 4K canvas, single-pixel truncation steps shrink to imperceptible sub-pixel fractions ($\le 0.25\text{px}$) when downscaled back to 1080×1920.
2. **Closed-Form Continuous Progress Equations**:
   Never use recursive frame accumulators (e.g., `x+0.8`), which compound rounding errors. Always evaluate camera coordinates as a direct function of normalized progress $(on / d)$ where $on$ is the current frame number and $d$ is total shot frames:
   - **Centered Push-In**: `scale=4320:7680,zoompan=z='1.0+0.16*(on/d)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=d:s=1080x1920:fps=30`
   - **Horizontal Pan (L to R)**: `scale=4320:7680,zoompan=z='1.15':x='(iw-iw/zoom)*(on/d)':y='(ih-ih/zoom)/2':d=d:s=1080x1920:fps=30`
   - **Vertical Pan Down**: `scale=4320:7680,zoompan=z='1.18':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*(on/d)':d=d:s=1080x1920:fps=30`
   - **Pull-Back**: `scale=4320:7680,zoompan=z='1.18-0.13*(on/d)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=d:s=1080x1920:fps=30`
   - **Action Punch-In**: `scale=4320:7680,zoompan=z='1.02+0.23*(on/d)':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=d:s=1080x1920:fps=30`

---

## 5b. CINEMATIC TRAVERSAL ENGINE (FULL-CONTENT CAMERA PANS)

The ambient blur technique (§4) keeps 100% of content visible but wastes screen space on blurred padding. The zoompan approach (§5) fills the frame but requires pre-cropping panels to 9:16, which **loses speech bubbles, characters, and compositions**.

### The Solution: Cinematic Traversal

Instead of cropping panels to fit 9:16, **scale the panel LARGE** and use a moving 9:16 crop window that **pans across the full artwork** during each shot. By the end, the viewer has seen ALL content.

```
Wide Panel (e.g., 728×490, ratio 1.49)
┌──────────────────────────────────────────────┐
│                                              │
│  t=0s      t=mid      t=end                 │
│  ┌──┐      ┌──┐      ┌──┐                   │
│  │  │  →→  │  │  →→  │  │  ← 9:16 window   │
│  │  │      │  │      │  │    slides across   │
│  └──┘      └──┘      └──┘                   │
│                                              │
└──────────────────────────────────────────────┘
```

### Implementation (FFmpeg crop filter)

**Why `crop` instead of `zoompan` for horizontal pans:**
- `zoompan`'s viewport inherits the INPUT aspect ratio — wide inputs produce wide viewports, causing distortion when forced to 9:16 output.
- `crop` extracts an arbitrary rectangle from any input, then `scale` resizes to output — no aspect ratio constraint.

**For wide horizontal panels (ratio > 0.5625):**
```
scale={scaled_w}:{canvas_h},crop=w={canvas_w}:h={canvas_h}:x='trunc(pan_range*(n/frames))':y=0,scale=1080:1920
```
- Scale panel height to fill canvas (7680px) → width overflows
- `pan_range = scaled_width - 4320`
- `n` = FFmpeg crop filter frame counter (NOT `on`, which is zoompan-only)
- `trunc()` ensures integer pixel coordinates

**For tall vertical panels (ratio < 0.5625):**
```
scale={canvas_w}:{scaled_h},crop=w={canvas_w}:h={canvas_h}:x=0:y='trunc(pan_range*(n/frames))',scale=1080:1920
```

**For near-9:16 panels:** Use standard `zoompan` push-in (§5).

### Critical FFmpeg Notes
1. **Use `n` not `on`**: In the `crop` filter, the frame counter variable is `n`. The variable `on` only exists inside `zoompan`.
2. **Force even dimensions**: `scaled_w = int(pw * sf) // 2 * 2` — libx264 requires even dimensions.
3. **Add `-framerate 30`** to `-loop 1` input for consistent frame timing.
4. **Wrap coordinates in `trunc()`** to avoid sub-pixel jitter.

### Module: `cinematic_traversal.py`
- `classify_panel(path)` → determines hpan / vpan / push_in strategy
- `build_traversal_filter(info, duration, motion_type)` → generates FFmpeg filter chain
- `generate_traversal_clip(panel, duration, output, ffmpeg)` → renders a single clip
- `extract_and_render_traversal_shots(beats, output_dir, ffmpeg)` → full pipeline
- `DOOM_TRAVERSAL_BEATS` → 7-shot ROI + motion map for Secret Wars #8

---

## 5c. SHOT-BY-SHOT VIDEO DIRECTION TEMPLATE

When planning or generating a comic video, break the narration into visual beats using this 12-field template:

```markdown
SHOT NUMBER: [1, 2, 3...]
TIMESTAMP: [00:00 - 00:08]
NARRATION: [Exact spoken words for this beat]
COMIC PANEL / IMAGE DESCRIPTION: [Source issue, page, panel description]
CAMERA ANGLE: [Low-angle, Eye-level, High-angle, Dutch tilt]
CAMERA MOVEMENT: [Slow cinematic push-in, Pan left-to-right, Static hold, Reframe]
FRAMING: [Wide shot, Medium close-up, Extreme close-up on eyes/hands]
ON-SCREEN ACTION: [What is happening visually in the panel]
CAPTION: [Yellow subtitle text broken into 2-3 word flashes]
SOUND EFFECT: [Low cinematic impact, whoosh, metal clank, riser, silence]
BACKGROUND MUSIC: [Dark ambient orchestral, building tension]
TRANSITION: [Hard cut, rapid punch-in, match cut]
SHOT DURATION: [e.g., 7.5s]
```

---

## 6. CASE STUDY: DOCTOR DOOM VS. THANOS (*SECRET WARS #8*)

### Story Summary
During Jonathan Hickman’s *Secret Wars* (2015), Doctor Doom wields the power of the Beyonders as God Emperor Doom. Thanos arrives with an army, believing Doom is a mere false god. When Thanos admits he has no Infinity Gauntlet, Doom effortlessly punches into Thanos's chest and rips out his entire spine and skull, reducing the Mad Titan to dust.

### Complete 58-Second Narration Script
> *"In the entire history of Marvel Comics, this is the most terrifying Doctor Doom moment ever written.*
> 
> *During Secret Wars, Doctor Doom took the power of the Beyonders and became God Emperor Doom, ruling over Battleworld. But then... Thanos arrived.*
> 
> *Thanos looked straight into the eyes of a literal god and laughed. He told Doom: 'You are a weak god. A pretender. It is YOU who should bow before ME.'*
> 
> *Doom didn't flinch. He calmly looked at the Mad Titan and asked a simple question: 'Do you have an Infinity Gauntlet now?'*
> 
> *Thanos smirked and said: 'I do not. Yet I remain Thanos. And for you, that will be enough.'*
> 
> *Big mistake. Without saying another word, God Emperor Doom stepped forward and punched straight into Thanos's chest.*
> 
> *In one effortless motion, Doom ripped Thanos's entire skeleton and spine straight out of his body. As the Mad Titan dissolved into dust, Doom coldly whispered: 'That appears... untrue.'"*

### Shot-by-Shot Breakdown Table

| Shot | Time | Framing & Subject | Narration / Dialogue | Visual Style |
| :---: | :---: | :--- | :--- | :--- |
| **01** | `00:00 - 00:08` | Wide: God Emperor Doom descending from glowing white sky | *"In the entire history of Marvel Comics, this is the most terrifying Doctor Doom moment ever written."* | Slow push-in; ambient blur padding; establishes godhood. |
| **02** | `00:08 - 00:16` | Full shot: Doom confronts Thanos & his armies | *"During Secret Wars, Doctor Doom took the power of the Beyonders... But then Thanos arrived."* | Static hold with slight drift; wide scale of the standoff. |
| **03** | `00:16 - 00:25` | Medium: Thanos smirking arrogantly | *"Thanos looked straight into the eyes of a literal god and laughed. 'You are a weak god... It is YOU who should bow before ME.'"* | Low-angle punch-in emphasizing Thanos's arrogance. |
| **04** | `00:25 - 00:33` | Extreme Close-Up: Doom's cold metallic mask & eyes | *"Doom didn't flinch. He calmly looked at the Mad Titan and asked a simple question: 'Do you have an Infinity Gauntlet now?'"* | Extreme close-up on Doom's impassive metal eyes. |
| **05** | `00:33 - 00:41` | Close-up: Thanos's confident grin | *"Thanos smirked and said: 'I do not. Yet I remain Thanos. And for you, that will be enough.'"* | Tight framing on Thanos before the sudden turn. |
| **06** | `00:41 - 00:49` | Action Beat: Doom punches into Thanos's chest | *"Big mistake. Without saying another word, God Emperor Doom stepped forward and punched straight into Thanos's chest."* | Hard cut; high-energy impact framing; instant transition. |
| **07** | `00:49 - 00:59` | Climax / Splash: Doom holds Thanos's ripped skeleton & spine | *"In one effortless motion, Doom ripped Thanos's entire skeleton and spine... 'That appears... untrue.'"* | Full vertical splash; Doom holding skull/spine; cold whisper. |

---

## 7. AUTOMATED WORKSPACE ENGINE (`comic_director.py`)

To make generating any comic explanation short seamless, the workspace includes `comic_director.py`.

### Key Features
1. **AI Script & Beat Generator**: Uses Gemini with the Comic Director Master Prompt to craft 140-word narrative scripts.
2. **Auto 9:16 Panel Formatter**: Ingests raw comic pages/panels from an input directory, applies Gaussian ambient blurring, and formats them to 1080×1920.
3. **Edge-TTS Voiceover**: Automatically records the narration using `en-US-ChristopherNeural` at `+12%` and extracts word timestamps into SRT.
4. **ASS Subtitle Engine**: Generates styled yellow captions with thick black outlines and lower-third positioning.
5. **High-Speed FFmpeg Concat**: Renders the complete 60-second video in 4 to 8 seconds.

### Quick Commands

#### 1. Rebuild / Test the Secret Wars Doom Video:
```powershell
.\venv\Scripts\python comic_director.py --demo
```

#### 2. Create a New Comic Video from a Folder of Comic Panels:
```powershell
.\venv\Scripts\python comic_director.py --project "batman_who_laughs" --panels "path/to/panels" --script "path/to/script.txt"
```

#### 3. Generate a Comic Video with AI Script from a Topic:
```powershell
.\venv\Scripts\python comic_director.py --project "magneto_adamantium" --story "Magneto rips the adamantium out of Wolverine's skeleton in Fatal Attractions" --panels "path/to/panels"
```

---

## 8. QUALITY CONTROL CHECKLIST

Before publishing any comic short, verify:
- [ ] **Duration**: Video is strictly between 50.0s and 59.5s (never exceeds 60s).
- [ ] **Canvas**: Video is strictly 1080×1920 at 30 FPS.
- [ ] **Artwork Integrity**: Original comic panel art is fully visible — ALL speech bubbles, characters, and compositions preserved. Camera pans traverse the full artwork by the end of each shot.
- [ ] **Frame Fill**: Every frame is filled with artwork (no large blur-padding regions). Use cinematic traversal for wide panels.
- [ ] **Subtitles**: Bold yellow text with 5px black outline, lower third, 2–3 words per flash, and perfectly synced to voiceover.
- [ ] **Voice**: Voiceover is clear, natural, dramatic, and not robotic.
- [ ] **Render Speed**: FFmpeg 1-pass completed cleanly without dropped PTS or missing subtitle events.


"""
Comic Analyzer — Gemini Vision-powered universal comic page analysis engine.

Takes ANY comic page images, uses Gemini Vision to:
1. Identify all panels/regions of interest with pixel coordinates
2. Extract dialogue/speech bubble text
3. Assess dramatic intensity and suggest camera movements
4. Select the best 5-7 scenes for a compelling short
5. Generate the narration script from visual content
6. Output a complete TRAVERSAL_BEATS map ready for rendering

This replaces all hardcoded ROI maps and makes the pipeline work for ANY comic.
"""
import json
import time
import base64
import re
from pathlib import Path
from PIL import Image
from typing import Optional

from config import GEMINI_API_KEY


# ─── GEMINI CLIENT ───────────────────────────────────────────────────

# Model fallback chain — tries each in order until one works
GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]


def _get_client():
    from google import genai
    return genai.Client(api_key=GEMINI_API_KEY)


def _call_gemini(client, contents, model: str = None, max_rounds: int = 3):
    """Call Gemini with automatic model fallback and exponential backoff.
    
    Tries each model in GEMINI_MODELS. If all fail with 503, waits with
    exponential backoff and retries the full chain up to max_rounds times.
    """
    models_to_try = [model] if model else GEMINI_MODELS

    last_error = None
    for round_num in range(max_rounds):
        if round_num > 0:
            wait = min(10 * (2 ** (round_num - 1)), 60)  # 10s, 20s, 40s, max 60s
            print(f"      ⏳ All models busy, waiting {wait}s before retry round {round_num + 1}...")
            time.sleep(wait)

        for m in models_to_try:
            try:
                response = client.models.generate_content(model=m, contents=contents)
                return response
            except Exception as e:
                last_error = e
                err_str = str(e)
                if "503" in err_str or "UNAVAILABLE" in err_str:
                    time.sleep(2)  # Brief pause between model switches
                    continue
                elif "404" in err_str or "NOT_FOUND" in err_str:
                    continue
                elif "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    time.sleep(5)
                    continue
                else:
                    raise

    raise last_error  # All rounds exhausted


def _encode_image_for_gemini(image_path: Path) -> dict:
    """Encode image as base64 inline data for Gemini Vision."""
    with open(image_path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    suffix = image_path.suffix.lower()
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(suffix, "image/jpeg")
    return {"inline_data": {"mime_type": mime, "data": data}}


# ─── PHASE 1: ANALYZE PAGES ─────────────────────────────────────────

PAGE_ANALYSIS_PROMPT = """You are an expert comic book analyst. Analyze this comic book page image and identify ALL distinct panels/regions.

For EACH panel or region of interest, provide:
1. **bbox**: Approximate bounding box as [x1, y1, x2, y2] in pixel coordinates (top-left origin)
2. **description**: What's happening visually (characters, action, expressions)
3. **dialogue**: Any visible speech bubble text (exact words if readable)
4. **intensity**: Rate 1-10 (1=calm establishing shot, 10=peak action/climax moment)
5. **panel_type**: One of: "establishing", "dialogue", "action", "reaction", "splash", "close_up"

The image dimensions are {width}x{height} pixels.

Return ONLY valid JSON in this exact format:
{{
  "page_description": "Brief overview of the entire page",
  "panels": [
    {{
      "id": 1,
      "bbox": [x1, y1, x2, y2],
      "description": "What's happening",
      "dialogue": "Speech text or empty string",
      "intensity": 7,
      "panel_type": "action"
    }}
  ]
}}"""


def analyze_comic_page(
    page_path: Path,
    client=None,
    model: str = None,
) -> dict:
    """
    Send a comic page to Gemini Vision and get structured panel analysis.
    Returns dict with page_description and list of panels with bboxes.
    """
    if client is None:
        client = _get_client()

    img = Image.open(page_path)
    w, h = img.size

    prompt = PAGE_ANALYSIS_PROMPT.format(width=w, height=h)
    image_part = _encode_image_for_gemini(page_path)

    for attempt in range(1, 4):
        try:
            response = _call_gemini(client, [prompt, image_part], model=model)
            text = response.text.strip()

            # Extract JSON from response (handle markdown code blocks)
            json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
            if json_match:
                text = json_match.group(1)
            elif not text.startswith("{"):
                # Try to find JSON object in the text
                start = text.find("{")
                end = text.rfind("}") + 1
                if start >= 0 and end > start:
                    text = text[start:end]

            result = json.loads(text)

            # Validate and clamp bboxes to image dimensions
            for panel in result.get("panels", []):
                bbox = panel.get("bbox", [0, 0, w, h])
                panel["bbox"] = [
                    max(0, min(bbox[0], w)),
                    max(0, min(bbox[1], h)),
                    max(0, min(bbox[2], w)),
                    max(0, min(bbox[3], h)),
                ]
                # Ensure bbox has positive area
                if panel["bbox"][2] <= panel["bbox"][0]:
                    panel["bbox"][2] = min(panel["bbox"][0] + 100, w)
                if panel["bbox"][3] <= panel["bbox"][1]:
                    panel["bbox"][3] = min(panel["bbox"][1] + 100, h)

            result["source_path"] = str(page_path)
            result["page_width"] = w
            result["page_height"] = h
            return result

        except json.JSONDecodeError as e:
            print(f"   ⚠️ JSON parse error (attempt {attempt}): {e}")
            if attempt < 3:
                time.sleep(attempt * 2)
        except Exception as e:
            print(f"   ⚠️ API error (attempt {attempt}): {e}")
            if attempt < 3:
                time.sleep(attempt * 3)

    # Fallback: return single full-page panel
    return {
        "page_description": "Full page (analysis failed)",
        "panels": [{
            "id": 1,
            "bbox": [0, 0, w, h],
            "description": "Full comic page",
            "dialogue": "",
            "intensity": 5,
            "panel_type": "splash",
        }],
        "source_path": str(page_path),
        "page_width": w,
        "page_height": h,
    }


def analyze_all_pages(
    pages_dir: Path,
    model: str = None,
) -> list[dict]:
    """Analyze all comic page images in a directory."""
    client = _get_client()

    page_files = sorted([
        p for p in pages_dir.iterdir()
        if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".webp"]
    ])

    if not page_files:
        raise FileNotFoundError(f"No comic page images found in {pages_dir}")

    print(f"📖 Analyzing {len(page_files)} comic pages with Gemini Vision...")
    all_pages = []

    for i, page_path in enumerate(page_files):
        print(f"   📄 Page {i+1}/{len(page_files)}: {page_path.name}...", end=" ")
        result = analyze_comic_page(page_path, client, model)
        num_panels = len(result.get("panels", []))
        print(f"→ {num_panels} panels detected")
        result["page_index"] = i
        result["page_file"] = page_path.name
        all_pages.append(result)
        # Rate limiting
        if i < len(page_files) - 1:
            time.sleep(1)

    total_panels = sum(len(p.get("panels", [])) for p in all_pages)
    print(f"   ✅ Total: {total_panels} panels across {len(all_pages)} pages")
    return all_pages


# ─── PHASE 1.5: COMPUTE PANEL-AWARE STRIPS ──────────────────────────

def compute_page_strips(page: dict) -> list[dict]:
    """
    Divide a comic page into 2-4 horizontal strips for the camera to traverse.
    
    Strategy: Split the page at natural "gutter" positions (horizontal gaps
    between panels). Each strip shows a complete section of the page with
    full visual compositions — no cutting through panel content.
    
    For pages with few panels, creates 2 strips (top/bottom halves).
    For pages with many panels, creates 3-4 strips.
    """
    panels = page.get("panels", [])
    pw = page["page_width"]
    ph = page["page_height"]
    
    MIN_STRIP_H = 300  # Minimum strip height
    
    if not panels or len(panels) <= 1:
        # Single panel or no panels — just use full page, maybe split in half
        if ph > MIN_STRIP_H * 2.5:
            mid = ph // 2
            return [
                _make_strip(panels, pw, 0, mid + 30, page),
                _make_strip(panels, pw, mid - 30, ph, page),
            ]
        return [_make_strip(panels, pw, 0, ph, page)]
    
    # Determine how many strips to create based on page height and panel count
    num_strips = min(4, max(2, len(panels) // 2 + 1))
    if ph < MIN_STRIP_H * 2:
        num_strips = 1
    elif ph < MIN_STRIP_H * 3:
        num_strips = 2
    
    # Find natural "gutter" y-positions — the horizontal gaps between panels
    # Build a coverage map: for each y, how many panels cover it
    # Gutters are y-positions with MINIMUM panel coverage
    
    # Collect all panel y-boundaries
    y_boundaries = []
    for p in panels:
        y_boundaries.append(p["bbox"][1])  # top
        y_boundaries.append(p["bbox"][3])  # bottom
    y_boundaries = sorted(set(y_boundaries))
    
    # Find candidate split points (between adjacent boundaries)
    # Score each by how many panels it cuts through
    split_candidates = []
    for i in range(len(y_boundaries) - 1):
        y_mid = (y_boundaries[i] + y_boundaries[i + 1]) // 2
        # Only consider split points that aren't too close to edges
        if y_mid < MIN_STRIP_H or y_mid > ph - MIN_STRIP_H:
            continue
        # Count panels that this y-line cuts through
        cuts = 0
        for p in panels:
            py1, py2 = p["bbox"][1], p["bbox"][3]
            if py1 < y_mid < py2:
                cuts += 1
        # Prefer splits at actual boundaries (between panels)
        gap_size = y_boundaries[i + 1] - y_boundaries[i]
        split_candidates.append({
            "y": y_mid,
            "cuts": cuts,
            "gap_size": gap_size,
            "score": -cuts * 1000 + gap_size,  # Prefer fewer cuts, larger gaps
        })
    
    # Sort by score (best splits first)
    split_candidates.sort(key=lambda s: s["score"], reverse=True)
    
    # Pick the best (num_strips - 1) split points
    num_splits = num_strips - 1
    chosen_splits = []
    for cand in split_candidates:
        # Ensure minimum distance from other chosen splits
        too_close = False
        for chosen_y in chosen_splits:
            if abs(cand["y"] - chosen_y) < MIN_STRIP_H:
                too_close = True
                break
        if not too_close:
            chosen_splits.append(cand["y"])
            if len(chosen_splits) >= num_splits:
                break
    
    # If we couldn't find enough good splits, use equal division
    if len(chosen_splits) < num_splits:
        step = ph // (num_splits + 1)
        chosen_splits = [step * (i + 1) for i in range(num_splits)]
    
    chosen_splits.sort()
    
    # Build strips from split points
    strip_boundaries = [0] + chosen_splits + [ph]
    strips = []
    for i in range(len(strip_boundaries) - 1):
        y1 = strip_boundaries[i]
        y2 = strip_boundaries[i + 1]
        
        # Add small overlap between strips (20px)
        if i > 0:
            y1 = max(0, y1 - 20)
        if i < len(strip_boundaries) - 2:
            y2 = min(ph, y2 + 20)
        
        # Find panels that belong to this strip (center within strip)
        strip_panels = []
        for p in panels:
            panel_cy = (p["bbox"][1] + p["bbox"][3]) / 2
            if y1 <= panel_cy <= y2:
                strip_panels.append(p)
        
        strips.append(_make_strip(strip_panels, pw, y1, y2, page))
    
    return strips


def _make_strip(panels: list, pw: int, y1: int, y2: int, page: dict) -> dict:
    """Create a strip dict from panel data."""
    if panels:
        intensity = max(p.get("intensity", 5) for p in panels)
        dialogue = " | ".join(
            p.get("dialogue", "") for p in panels if p.get("dialogue")
        )
        description = " → ".join(
            p.get("description", "")[:60] for p in panels
        )
        panel_type = max(
            (p.get("panel_type", "scene") for p in panels),
            key=lambda t: {"splash": 5, "action": 4, "close_up": 3,
                           "reaction": 2, "dialogue": 1, "establishing": 0}.get(t, 0)
        )
    else:
        intensity = 5
        dialogue = ""
        description = "Page section"
        panel_type = "scene"
    
    return {
        "y1": y1,
        "y2": y2,
        "width": pw,
        "height": y2 - y1,
        "panels": panels,
        "intensity": intensity,
        "dialogue": dialogue,
        "description": description,
        "panel_type": panel_type,
    }


def compute_all_strips(all_pages: list[dict]) -> list[dict]:
    """Compute panel-aware strips for all pages. Returns flat list with page info."""
    all_strips = []
    for page in all_pages:
        strips = compute_page_strips(page)
        for j, strip in enumerate(strips):
            strip["page_index"] = page["page_index"]
            strip["page_file"] = page["page_file"]
            strip["page_width"] = page["page_width"]
            strip["page_height"] = page["page_height"]
            strip["source_path"] = page["source_path"]
            strip["strip_index"] = j
            strip["strip_id"] = f"p{page['page_index']}_s{j}"
            all_strips.append(strip)
    
    return all_strips


# ─── PHASE 2: SELECT BEST SCENES (STRIP-BASED) ──────────────────────

SCENE_SELECTION_PROMPT = """You are a cinematic comic video director creating a 55-59 second YouTube Short.

I have pre-computed HORIZONTAL STRIPS from comic pages. Each strip follows actual panel boundaries and spans the full page width. Your job: pick {num_beats} strips and arrange them into a compelling narrative.

AVAILABLE STRIPS:
{strips_json}

STORY CONTEXT: {story_context}

RULES:
1. Follow this CHRONOLOGICAL narrative arc from the comic pages:
   - HOOK (5-7s): An establishing shot that sets the scene — wide or dramatic, NOT the climax
   - CONTEXT (8-10s): Setup — introduce the conflict, characters arriving
   - DEVELOPMENT (8-10s): Escalation — dialogue, tension building
   - CONFLICT (7-9s): Turning point — the challenge or fatal mistake
   - TURNING POINT (7-9s): The moment before everything changes
   - CLIMAX (7-9s): Peak action — the brutal/epic payoff
   - CONCLUSION (10-12s): The aftermath or final iconic image — LONGEST shot
2. Pick strips with HIGH intensity scores and clear action/emotion/dialogue
3. Use strips from DIFFERENT pages to tell the full story
4. NEVER use the same strip_id more than ONCE. Each shot must show DIFFERENT content.
5. For camera motion — USE VARIETY, do NOT repeat the same motion 3+ times:
   - "hpan" — Pans left-to-right across the strip (for wide strips with action/multiple characters)
   - "hpan_reverse" — right-to-left (use 1-2 times for visual variety)
   - "push_in" — dramatic zoom into center (for splash panels, close-ups, or final dramatic moments. ONLY for strips with height >= 400px)
   - "pull_back" — zoom out reveal (for establishing shots, context, or wide reveals)
   - Use at LEAST 3 different motion types across all beats
6. Duration: Total of all beat durations MUST be EXACTLY 59.0 seconds. Distribute as above.
7. The CONCLUSION (last beat) should be the LONGEST duration (10-12s) and show the most iconic/climactic artwork.
8. The HOOK (first beat) should use "pull_back" or "push_in" for dramatic effect.
9. The CLIMAX beat should show the peak action moment.

Return ONLY valid JSON:
{{
  "beats": [
    {{
      "strip_id": "p0_s1",
      "motion": "hpan",
      "duration": 7.5,
      "narrative_role": "hook",
      "description": "What this shot shows and why it hooks the viewer"
    }}
  ],
  "story_summary": "One paragraph summary of the full story"
}}"""


def select_story_beats(
    all_pages: list[dict],
    story_context: str,
    num_beats: int = 7,
    model: str = None,
    all_strips: list[dict] = None,
) -> dict:
    """
    Use Gemini to select the best STRIPS and arrange them into narrative beats.
    Now uses pre-computed panel-aware strips instead of arbitrary y-ranges.
    Returns the beat map + story summary.
    """
    client = _get_client()

    # Compute strips from panel bboxes if not provided
    if all_strips is None:
        all_strips = compute_all_strips(all_pages)

    print(f"   📊 {len(all_strips)} panel-aware strips available:")
    for s in all_strips:
        ratio = s["width"] / s["height"]
        print(f"      {s['strip_id']}: [{s['y1']},{s['y2']}] "
              f"({s['width']}×{s['height']}, ratio={ratio:.1f}) "
              f"intensity={s['intensity']} | {s['description'][:60]}")

    # Prepare compact strip info for Gemini
    strips_for_prompt = []
    for s in all_strips:
        strips_for_prompt.append({
            "strip_id": s["strip_id"],
            "page_index": s["page_index"],
            "page_file": s["page_file"],
            "y_range": f"[{s['y1']}, {s['y2']}]",
            "size": f"{s['width']}×{s['height']}",
            "intensity": s["intensity"],
            "dialogue": s["dialogue"][:100] if s["dialogue"] else "",
            "description": s["description"][:120],
            "panel_type": s["panel_type"],
        })

    prompt = SCENE_SELECTION_PROMPT.format(
        num_beats=num_beats,
        strips_json=json.dumps(strips_for_prompt, indent=2),
        story_context=story_context,
    )

    # Build a lookup for fast strip resolution
    strip_lookup = {s["strip_id"]: s for s in all_strips}

    for attempt in range(1, 6):
        try:
            response = _call_gemini(client, prompt, model=model, max_rounds=3)
            text = response.text.strip()

            # Extract JSON
            json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
            if json_match:
                text = json_match.group(1)
            elif not text.startswith("{"):
                start = text.find("{")
                end = text.rfind("}") + 1
                if start >= 0 and end > start:
                    text = text[start:end]

            result = json.loads(text)

            # Validate beats
            beats = result.get("beats", [])
            if len(beats) < 3:
                raise ValueError(f"Only {len(beats)} beats returned, need at least 3")

            # Check for duplicate strip_ids (require unique strips)
            strip_ids_used = [b.get("strip_id", "") for b in beats]
            if len(set(strip_ids_used)) < len(beats) * 0.6:
                # Too many duplicates — more than 40% are reused
                raise ValueError(f"Too many duplicate strip_ids: {strip_ids_used}")

            # Resolve strip_id → bbox for each beat
            for beat in beats:
                sid = beat.get("strip_id", "")
                if sid in strip_lookup:
                    s = strip_lookup[sid]
                    beat["page_index"] = s["page_index"]
                    beat["bbox"] = [0, s["y1"], s["width"], s["y2"]]
                    beat["_strip"] = s
                elif "page_index" not in beat or "bbox" not in beat:
                    # Fallback: use first strip
                    s = all_strips[0]
                    beat["page_index"] = s["page_index"]
                    beat["bbox"] = [0, s["y1"], s["width"], s["y2"]]
                    beat["_strip"] = s
                    print(f"   ⚠️ Unknown strip_id '{sid}', using fallback")

            # Normalize durations to total exactly 59.0s
            total_dur = sum(b["duration"] for b in beats)
            if abs(total_dur - 59.0) > 1.0:
                scale = 59.0 / total_dur
                for b in beats:
                    b["duration"] = round(b["duration"] * scale, 2)
                # Adjust last beat to absorb rounding error
                adjusted_total = sum(b["duration"] for b in beats)
                beats[-1]["duration"] = round(beats[-1]["duration"] + (59.0 - adjusted_total), 2)

            return result

        except json.JSONDecodeError as e:
            print(f"   ⚠️ JSON parse error in beat selection (attempt {attempt}): {e}")
            if attempt < 5:
                time.sleep(attempt * 3)
        except Exception as e:
            print(f"   ⚠️ Beat selection error (attempt {attempt}): {e}")
            if attempt < 5:
                time.sleep(attempt * 5)

    raise RuntimeError("Failed to select story beats after 5 attempts")


# ─── PHASE 3: GENERATE NARRATION SCRIPT ─────────────────────────────

NARRATION_PROMPT = """You are an expert comic-book storyteller for YouTube Shorts. Write a HIGH-RETENTION narration script based on this story and visual breakdown.

STORY CONTEXT: {story_context}

SHOT-BY-SHOT VISUAL BREAKDOWN:
{beats_description}

STRICT RULES:
1. Script MUST be EXACTLY between 135 and 145 words. COUNT CAREFULLY. At +12% speech speed, 140 words = 58.5 seconds.
2. Follow the narrative arc: HOOK → CONTEXT → DEVELOPMENT → CONFLICT → CLIMAX → CONCLUSION
3. Sound like a passionate comic enthusiast explaining an unbelievable moment to a friend.
4. Include dramatic pauses with "..." for tension.
5. Reference specific character names and actions visible in the panels.
6. End with a chilling, memorable final line or character quote.
7. Return ONLY the spoken narration text. No stage directions, timestamps, or brackets.
8. The opening line MUST be a shocking hook that makes viewers stop scrolling (e.g. "In the entire history of Marvel Comics..." or "This is the single most terrifying moment...").

WRITE THE SCRIPT NOW:"""


def generate_narration(
    beats: list[dict],
    story_context: str,
    story_summary: str = "",
    model: str = None,
) -> str:
    """Generate narration script from selected beats."""
    client = _get_client()

    beats_desc = "\n".join(
        f"Shot {i+1} ({b['duration']:.1f}s) [{b.get('narrative_role', 'scene')}]: {b['description']}"
        for i, b in enumerate(beats)
    )

    full_context = story_context
    if story_summary:
        full_context += f"\n\nSTORY SUMMARY: {story_summary}"

    prompt = NARRATION_PROMPT.format(
        story_context=full_context,
        beats_description=beats_desc,
    )

    for attempt in range(1, 6):
        try:
            response = _call_gemini(client, prompt, model=model, max_rounds=3)
            script = response.text.strip()
            # Remove any markdown formatting
            script = re.sub(r'^```.*?\n', '', script)
            script = re.sub(r'\n```$', '', script)
            word_count = len(script.split())
            print(f"   📝 Script generated: {word_count} words")
            
            # Validate word count — must be 125-155 words for proper audio timing
            if word_count < 125:
                print(f"   ⚠️ Script too short ({word_count} words < 125), retrying...")
                if attempt < 5:
                    time.sleep(attempt * 2)
                    continue
            elif word_count > 160:
                print(f"   ⚠️ Script too long ({word_count} words > 160), retrying...")
                if attempt < 5:
                    time.sleep(attempt * 2)
                    continue
            
            return script
        except Exception as e:
            print(f"   ⚠️ Script generation error (attempt {attempt}): {e}")
            if attempt < 5:
                time.sleep(attempt * 5)

    raise RuntimeError("Failed to generate narration script after 5 attempts")


# ─── PHASE 4: BUILD TRAVERSAL BEATS ─────────────────────────────────

def build_universal_beats(
    selected: dict,
    all_pages: list[dict],
) -> list[dict]:
    """
    Convert Gemini's beat selection into the TRAVERSAL_BEATS format
    that cinematic_traversal.py expects.

    Uses panel-aware strip boundaries (from Phase 1.5) so strips always
    follow actual panel edges. Enforces full page width and proper motions.
    
    Key rules from the COMIC_VIDEO_DIRECTOR_GUIDE:
    - Each shot must fill the 9:16 frame with artwork
    - Camera pans traverse full artwork during each shot
    - Use variety of motions (not all hpan)
    - Total duration ~59 seconds
    """
    MIN_STRIP_H = 300  # Minimum strip height — prevents over-zoomed thin strips
    MAX_STRIP_H_FOR_HPAN = 800  # Above this, strips are too tall for hpan (use push_in/vpan)
    beats = selected["beats"]
    traversal_beats = []

    # Track motion usage for enforcing variety
    motion_counts = {}

    for i, beat in enumerate(beats):
        page_idx = beat["page_index"]
        # Clamp page_index to valid range
        if page_idx < 0 or page_idx >= len(all_pages):
            print(f"   ⚠️ Beat {i+1}: page_index {page_idx} out of range, clamping to 0")
            page_idx = 0
        page = all_pages[page_idx]
        source_path = page["source_path"]
        pw, ph = page["page_width"], page["page_height"]
        
        # Get bbox from resolved strip or beat
        bbox = beat.get("bbox", [0, 0, pw, ph])
        x1, y1, x2, y2 = bbox

        # ── ENFORCE FULL-WIDTH STRIPS ──────────────────────────────
        x1 = 0
        x2 = pw

        # Clamp y coordinates
        y1 = max(0, min(y1, ph - MIN_STRIP_H))
        y2 = max(y1 + MIN_STRIP_H, min(y2, ph))

        # Ensure minimum strip height
        strip_h = y2 - y1
        if strip_h < MIN_STRIP_H:
            cy = (y1 + y2) // 2
            y1 = max(0, cy - MIN_STRIP_H // 2)
            y2 = min(ph, y1 + MIN_STRIP_H)
            y1 = max(0, y2 - MIN_STRIP_H)
            print(f"   🔧 Beat {i+1}: strip too short ({strip_h}px) → expanded to y=[{y1},{y2}] ({y2-y1}px)")

        # ── AUTO-CORRECT CAMERA MOTION (with variety enforcement) ──
        strip_w = x2 - x1
        strip_h = y2 - y1
        strip_ratio = strip_w / strip_h

        motion = beat.get("motion", "hpan")

        # Geometric constraints — override impossible motions
        if strip_ratio > 1.8:
            # Very wide — hpan is the ONLY good choice (push_in zooms into borders)
            if motion not in ("hpan", "hpan_reverse"):
                motion = "hpan"
        elif strip_ratio > 0.85:
            # Moderately wide — hpan or push_in both work
            if motion not in ("hpan", "hpan_reverse", "push_in", "pull_back"):
                motion = "hpan"
        elif strip_ratio > 0.5:
            # Near square — push_in/pull_back preferred
            if motion not in ("push_in", "pull_back", "hpan", "hpan_reverse"):
                motion = "push_in"
        else:
            # Very tall — vpan
            if motion not in ("vpan", "vpan_reverse", "push_in"):
                motion = "vpan"

        # Variety enforcement: don't let any single motion dominate (>= 4 uses)
        motion_counts[motion] = motion_counts.get(motion, 0) + 1
        if motion_counts[motion] >= 4 and strip_ratio > 0.85:
            # Try alternatives
            alternatives = ["push_in", "pull_back", "hpan_reverse", "hpan"]
            for alt in alternatives:
                if motion_counts.get(alt, 0) < 2:
                    if alt in ("push_in", "pull_back") and strip_ratio > 1.8:
                        continue  # Can't push_in on very wide strips
                    motion_counts[motion] -= 1
                    motion = alt
                    motion_counts[motion] = motion_counts.get(motion, 0) + 1
                    print(f"   🔄 Beat {i+1}: switched to {motion} for variety")
                    break

        roi = (x1, y1, x2, y2)
        print(f"   📐 Beat {i+1}: [{x1},{y1},{x2},{y2}] ({strip_w}×{strip_h}, ratio={strip_ratio:.2f}) → {motion}")

        traversal_beats.append({
            "source": source_path,
            "roi": roi,
            "motion": motion,
            "dur": beat["duration"],
            "name": f"{beat.get('narrative_role', 'scene').title()}: {beat['description'][:60]}",
        })

    return traversal_beats


# ─── MASTER: ANALYZE → SELECT → SCRIPT → BEATS ─────────────────────

def auto_analyze_comic(
    pages_dir: Path,
    story_context: str,
    num_beats: int = 7,
    model: str = None,
) -> dict:
    """
    Full automatic analysis pipeline:
    1. Analyze all pages with Gemini Vision (cached to pages_analysis.json)
    2. Select best scenes as story beats
    3. Generate narration script
    4. Build traversal beat map

    Returns dict with: traversal_beats, script, story_summary, analysis
    """
    pages_dir = Path(pages_dir)

    # 1. Analyze all pages (with caching to avoid re-running expensive Vision calls)
    pages_cache = pages_dir / "pages_analysis.json"
    if pages_cache.exists():
        print("=" * 60)
        print("🔍 PHASE 1: Loading cached page analysis...")
        print("=" * 60)
        with open(pages_cache, "r", encoding="utf-8") as f:
            all_pages = json.load(f)
        total_panels = sum(len(p.get("panels", [])) for p in all_pages)
        print(f"   📂 Loaded {total_panels} panels across {len(all_pages)} pages from cache")
    else:
        print("=" * 60)
        print("🔍 PHASE 1: Analyzing comic pages with Gemini Vision...")
        print("=" * 60)
        all_pages = analyze_all_pages(pages_dir, model=model)
        # Cache Phase 1 results
        with open(pages_cache, "w", encoding="utf-8") as f:
            json.dump(all_pages, f, indent=2)
        print(f"   💾 Page analysis cached to {pages_cache}")

    # 1.5. Compute panel-aware strips
    print("\n" + "=" * 60)
    print("📐 PHASE 1.5: Computing panel-aware strips...")
    print("=" * 60)
    all_strips = compute_all_strips(all_pages)
    print(f"   ✅ {len(all_strips)} strips computed from panel boundaries")

    # 2. Select story beats (using pre-computed strips)
    print("\n" + "=" * 60)
    print("🎬 PHASE 2: Selecting best scenes for the narrative...")
    print("=" * 60)
    selected = select_story_beats(all_pages, story_context, num_beats, model=model,
                                   all_strips=all_strips)
    print(f"   ✅ Selected {len(selected['beats'])} beats")
    for i, b in enumerate(selected["beats"]):
        print(f"      Shot {i+1} ({b['duration']:.1f}s) [{b.get('narrative_role', '?')}]: {b['description'][:70]}")

    # 3. Generate narration script
    print("\n" + "=" * 60)
    print("📝 PHASE 3: Generating narration script...")
    print("=" * 60)
    script = generate_narration(
        selected["beats"],
        story_context,
        selected.get("story_summary", ""),
        model=model,
    )

    # 4. Build traversal beats
    print("\n" + "=" * 60)
    print("🎥 PHASE 4: Building camera traversal map...")
    print("=" * 60)
    traversal_beats = build_universal_beats(selected, all_pages)
    total_dur = sum(b["dur"] for b in traversal_beats)
    print(f"   ✅ {len(traversal_beats)} traversal beats, total duration: {total_dur:.1f}s")

    return {
        "traversal_beats": traversal_beats,
        "script": script,
        "story_summary": selected.get("story_summary", ""),
        "analysis": all_pages,
        "selected": selected,
    }


# ─── CLI TEST ────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python comic_analyzer.py <pages_dir> <story_context>")
        print('Example: python comic_analyzer.py temp/doom_panels "Doctor Doom vs Thanos in Secret Wars #8"')
        sys.exit(1)

    pages_dir = Path(sys.argv[1])
    story = " ".join(sys.argv[2:])

    result = auto_analyze_comic(pages_dir, story)

    print("\n" + "=" * 60)
    print("📋 RESULTS")
    print("=" * 60)
    print(f"\nStory Summary: {result['story_summary']}")
    print(f"\nScript ({len(result['script'].split())} words):")
    print(result['script'])
    print(f"\nTraversal Beats:")
    for i, b in enumerate(result['traversal_beats']):
        print(f"  Shot {i+1} ({b['dur']:.1f}s) [{b['motion']}]: {b['name']}")


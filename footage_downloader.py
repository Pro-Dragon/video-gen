"""
Footage Downloader — Downloads royalty-free stock videos from Pixabay API,
or generates matching AI visual scenes via Pollinations (100% free, no key needed),
with cinematic gradient fallback.
"""
import requests
import urllib.parse
import numpy as np
from pathlib import Path
from PIL import Image
from config import PIXABAY_API_KEY, TEMP_DIR, VIDEO_WIDTH, VIDEO_HEIGHT


def search_pixabay_videos(query: str, per_page: int = 5) -> list[dict]:
    """Search Pixabay for stock videos matching the query."""
    if not PIXABAY_API_KEY or PIXABAY_API_KEY == "your_pixabay_api_key_here":
        return []

    url = "https://pixabay.com/api/videos/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": query,
        "per_page": per_page,
        "safesearch": "true",
        "order": "popular",
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
    except Exception as e:
        print(f"⚠️  Pixabay search error: {e}")
        return []

    videos = []
    for hit in data.get("hits", []):
        video_data = hit.get("videos", {})
        for quality in ["medium", "small", "large"]:
            vinfo = video_data.get(quality, {})
            if vinfo.get("url"):
                videos.append({
                    "id": hit["id"],
                    "url": vinfo["url"],
                    "width": vinfo.get("width", 0),
                    "height": vinfo.get("height", 0),
                    "duration": hit.get("duration", 10),
                })
                break

    return videos


def download_video(url: str, save_path: Path) -> Path:
    """Download a video from URL to local path."""
    response = requests.get(url, stream=True, timeout=60)
    response.raise_for_status()

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    return save_path


def _generate_gradient_frame(
    width: int, height: int, color1: tuple, color2: tuple
) -> np.ndarray:
    """Generate a vertical gradient image as a numpy array."""
    arr = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(height):
        ratio = y / height
        r = int(color1[0] * (1 - ratio) + color2[0] * ratio)
        g = int(color1[1] * (1 - ratio) + color2[1] * ratio)
        b = int(color1[2] * (1 - ratio) + color2[2] * ratio)
        arr[y, :] = [r, g, b]
    return arr


def generate_fallback_backgrounds(count: int = 5) -> list[Path]:
    """Generate cinematic gradient backgrounds when no other visuals are available."""
    bg_dir = TEMP_DIR / "footage"
    bg_dir.mkdir(exist_ok=True)

    palettes = [
        ((20, 20, 60), (10, 10, 30)),
        ((40, 10, 30), (15, 5, 20)),
        ((10, 30, 30), (5, 15, 15)),
        ((30, 20, 40), (10, 5, 20)),
        ((20, 25, 15), (8, 12, 5)),
        ((35, 25, 10), (15, 10, 5)),
        ((15, 15, 35), (5, 5, 15)),
        ((30, 15, 15), (12, 5, 5)),
    ]

    paths = []
    for i in range(min(count, len(palettes))):
        c1, c2 = palettes[i]
        frame = _generate_gradient_frame(VIDEO_WIDTH, VIDEO_HEIGHT, c1, c2)
        img_path = bg_dir / f"bg_{i:03d}.png"
        img = Image.fromarray(frame)
        img.save(str(img_path))
        paths.append(img_path)

    print(f"   ✅ Generated {len(paths)} gradient backgrounds")
    return paths


def generate_ai_images(search_terms: list[str]) -> list[Path]:
    """
    Generate AI scene visuals matching each search term using Pollinations (free).
    """
    footage_dir = TEMP_DIR / "footage"
    footage_dir.mkdir(exist_ok=True)
    images = []

    print("🎨 Generating custom AI visual scenes for this topic...")
    for idx, term in enumerate(search_terms[:4]):
        prompt = f"cinematic dramatic 8k vertical photograph of {term}, moody lighting, photorealistic, 9:16 vertical"
        encoded = urllib.parse.quote(prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=720&height=1280&nologo=true&seed={idx * 47 + 11}"
        try:
            r = requests.get(url, timeout=12)
            if r.status_code == 200 and len(r.content) > 10000:
                p = footage_dir / f"ai_scene_{idx:03d}.jpg"
                p.write_bytes(r.content)
                images.append(p)
                print(f"   ✅ Generated scene {idx+1}/{min(4, len(search_terms))}: '{term}'")
        except Exception:
            pass

    if not images:
        print("   ⚠️  AI generation unavailable — using cinematic gradients")
        return generate_fallback_backgrounds(count=5)

    return images


def fetch_footage(search_terms: list[str]) -> list[Path]:
    """
    Fetch footage for the video:
    1. Try Pixabay if API key is provided
    2. Otherwise generate custom AI images matching the story scenes
    3. Fallback to cinematic gradients
    """
    footage_dir = TEMP_DIR / "footage"
    footage_dir.mkdir(exist_ok=True)

    # 1. Pixabay check
    if PIXABAY_API_KEY and PIXABAY_API_KEY != "your_pixabay_api_key_here":
        downloaded = []
        clip_index = 0
        for term in search_terms:
            print(f"🔍 Searching Pixabay for: '{term}'")
            try:
                videos = search_pixabay_videos(term, per_page=2)
            except Exception:
                continue

            for video_info in videos:
                clip_path = footage_dir / f"clip_{clip_index:03d}.mp4"
                try:
                    download_video(video_info["url"], clip_path)
                    downloaded.append(clip_path)
                    clip_index += 1
                except Exception:
                    pass

        if downloaded:
            print(f"✅ Downloaded {len(downloaded)} stock video clips")
            return downloaded

    # 2. Free AI image generation
    return generate_ai_images(search_terms)


if __name__ == "__main__":
    terms = ["ancient coffee cup", "dancing goats ethiopia", "steaming coffee mug"]
    clips = fetch_footage(terms)
    print(f"Clips: {clips}")

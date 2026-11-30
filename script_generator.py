"""
Script Generator — Uses Gemini API to create viral short-form video scripts.
"""
import time
from google import genai
from google.genai import errors as genai_errors
from config import GEMINI_API_KEY, SCRIPT_PROMPT_TEMPLATE

# Models to try in order (fallback chain)
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def _get_client() -> genai.Client:
    """Create and return a Gemini client."""
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        raise ValueError(
            "GEMINI_API_KEY not set! Get one free at https://aistudio.google.com/apikey "
            "and put it in .env"
        )
    return genai.Client(api_key=GEMINI_API_KEY)


def _call_gemini(client: genai.Client, prompt: str, max_retries: int = 3) -> str:
    """Call Gemini with automatic retry and model fallback."""
    for model_name in MODELS:
        for attempt in range(1, max_retries + 1):
            try:
                print(f"   🤖 Trying {model_name} (attempt {attempt})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                return response.text.strip()
            except genai_errors.ServerError as e:
                if "503" in str(e) or "UNAVAILABLE" in str(e):
                    wait = attempt * 5
                    print(f"   ⏳ Model busy, retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"   ⚠️  Server error with {model_name}: {e}")
                    break
            except genai_errors.ClientError as e:
                if "404" in str(e):
                    print(f"   ⚠️  Model {model_name} not available, trying next...")
                    break
                raise
            except Exception as e:
                print(f"   ⚠️  Unexpected error: {e}")
                if attempt < max_retries:
                    time.sleep(3)

    raise RuntimeError("All Gemini models failed. Please try again later.")


def generate_script(topic: str) -> str:
    """Generate a narration script for the given topic using Gemini."""
    client = _get_client()
    prompt = SCRIPT_PROMPT_TEMPLATE.format(topic=topic)
    script = _call_gemini(client, prompt)
    print(f"✅ Script generated ({len(script.split())} words)")
    return script


def generate_search_terms(topic: str, script: str) -> list[str]:
    """Generate Pixabay search terms from the topic and script using Gemini."""
    client = _get_client()

    prompt = f"""Given this video topic and script, generate 5 short search terms 
(1-3 words each) that I can use to find relevant stock footage on Pixabay.

Topic: {topic}
Script: {script}

Return ONLY the search terms, one per line, nothing else. Make them visual and 
concrete (e.g., "coffee beans", "ancient forest", "ocean waves"). 
Avoid abstract terms."""

    text = _call_gemini(client, prompt)
    terms = [line.strip() for line in text.split("\n") if line.strip()]
    print(f"✅ Search terms: {terms}")
    return terms[:5]


if __name__ == "__main__":
    script = generate_script("The Strange Story Behind Coffee")
    print("\n--- SCRIPT ---")
    print(script)
    terms = generate_search_terms("The Strange Story Behind Coffee", script)
    print(f"\n--- SEARCH TERMS ---\n{terms}")

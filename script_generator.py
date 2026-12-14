"""
Script Generator — Uses Gemini API to create viral short-form video scripts.
"""
from config import SCRIPT_PROMPT_TEMPLATE
from gemini_client import generate_with_fallback


def generate_script(topic: str) -> str:
    """Generate a narration script for the given topic using Gemini."""
    prompt = SCRIPT_PROMPT_TEMPLATE.format(topic=topic)
    script = generate_with_fallback(prompt).text.strip()
    print(f"✅ Script generated ({len(script.split())} words)")
    return script


def generate_search_terms(topic: str, script: str) -> list[str]:
    """Generate Pixabay search terms from the topic and script using Gemini."""
    prompt = f"""Given this video topic and script, generate 5 short search terms 
(1-3 words each) that I can use to find relevant stock footage on Pixabay.

Topic: {topic}
Script: {script}

Return ONLY the search terms, one per line, nothing else. Make them visual and 
concrete (e.g., "coffee beans", "ancient forest", "ocean waves"). 
Avoid abstract terms."""

    text = generate_with_fallback(prompt).text.strip()
    terms = [line.strip() for line in text.split("\n") if line.strip()]
    print(f"✅ Search terms: {terms}")
    return terms[:5]


if __name__ == "__main__":
    script = generate_script("The Strange Story Behind Coffee")
    print("\n--- SCRIPT ---")
    print(script)
    terms = generate_search_terms("The Strange Story Behind Coffee", script)
    print(f"\n--- SEARCH TERMS ---\n{terms}")

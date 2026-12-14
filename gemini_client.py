"""
Shared Gemini API client with automatic multi-key and model fallback rotation.
When an API key hits rate/quota limits (429 / RESOURCE_EXHAUSTED) or fails auth,
it automatically shifts to the next configured key in .env.
"""
import time
from google import genai
from config import GEMINI_API_KEYS

GEMINI_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash"]

_KEY_POOL: list[str] = list(GEMINI_API_KEYS)
_CURRENT_KEY_IDX: int = 0
_EXHAUSTED_KEYS: set[int] = set()


def _is_key_limit_or_auth_error(err_str: str) -> bool:
    upper = err_str.upper()
    return any(
        token in upper
        for token in (
            "429",
            "RESOURCE_EXHAUSTED",
            "QUOTA",
            "RATE_LIMIT",
            "API_KEY_INVALID",
            "API KEY EXPIRED",
            "PERMISSION_DENIED",
            "401",
            "403",
        )
    )


def _is_model_not_found(err_str: str) -> bool:
    upper = err_str.upper()
    return "404" in upper or "NOT_FOUND" in upper


def _is_transient_unavailable(err_str: str) -> bool:
    upper = err_str.upper()
    return "503" in upper or "UNAVAILABLE" in upper


def get_active_client(key_pool: list[str] | None = None) -> genai.Client:
    """Return a genai.Client for the currently active non-exhausted API key."""
    pool = key_pool if key_pool is not None else _KEY_POOL
    if not pool:
        raise ValueError(
            "No GEMINI_API_KEY configured! Get one at https://aistudio.google.com/apikey "
            "and add it to .env (supports GEMINI_API_KEY, GEMINI_API_KEYS, or GEMINI_API_KEY_2)."
        )
    idx = _CURRENT_KEY_IDX % len(pool)
    return genai.Client(api_key=pool[idx])


def reset_key_state(keys: list[str] | None = None) -> None:
    """Reset rotation state (optionally replacing the active key pool)."""
    global _KEY_POOL, _CURRENT_KEY_IDX, _EXHAUSTED_KEYS
    if keys is not None:
        _KEY_POOL = list(keys)
    _CURRENT_KEY_IDX = 0
    _EXHAUSTED_KEYS = set()


def generate_with_fallback(
    contents,
    model: str | None = None,
    max_rounds: int = 3,
    client_factory=None,
):
    """Call Gemini with automatic API key rotation and model fallback."""
    global _CURRENT_KEY_IDX

    if not _KEY_POOL:
        raise ValueError(
            "No GEMINI_API_KEY configured! Add GEMINI_API_KEY (and optional GEMINI_API_KEY_2 / GEMINI_API_KEYS) to .env."
        )

    models_to_try = [model] if model else GEMINI_MODELS
    make_client = client_factory or (lambda key: genai.Client(api_key=key))
    last_error = None

    for round_num in range(max_rounds):
        available_indices = [
            ( _CURRENT_KEY_IDX + offset ) % len(_KEY_POOL)
            for offset in range(len(_KEY_POOL))
            if ((_CURRENT_KEY_IDX + offset) % len(_KEY_POOL)) not in _EXHAUSTED_KEYS
        ]

        if not available_indices:
            raise RuntimeError(
                f"All {len(_KEY_POOL)} configured Gemini API key(s) hit quota/rate limits or failed auth. "
                "Add a new key in .env (GEMINI_API_KEY_2=... or GEMINI_API_KEYS=...) and re-run."
            )

        if round_num > 0:
            wait = min(10 * (2 ** (round_num - 1)), 60)
            print(f"      ⏳ All models busy, waiting {wait}s before retry round {round_num + 1}...")
            time.sleep(wait)

        for key_idx in available_indices:
            _CURRENT_KEY_IDX = key_idx
            client = make_client(_KEY_POOL[key_idx])

            for m in models_to_try:
                try:
                    return client.models.generate_content(model=m, contents=contents)
                except Exception as e:
                    last_error = e
                    err_str = str(e)
                    if _is_key_limit_or_auth_error(err_str):
                        _EXHAUSTED_KEYS.add(key_idx)
                        remaining = len(_KEY_POOL) - len(_EXHAUSTED_KEYS)
                        print(
                            f"   🔑 Gemini key #{key_idx + 1} hit limit/auth error; "
                            f"{'shifting to next API key...' if remaining > 0 else 'no backup keys left.'}"
                        )
                        break  # Stop trying models on this exhausted key; rotate immediately
                    elif _is_model_not_found(err_str):
                        continue
                    elif _is_transient_unavailable(err_str):
                        time.sleep(2)
                        continue
                    else:
                        raise

    if len(_EXHAUSTED_KEYS) >= len(_KEY_POOL):
        raise RuntimeError(
            f"All {len(_KEY_POOL)} configured Gemini API key(s) hit quota/rate limits. "
            "Add a new key in .env (GEMINI_API_KEY_2=... or GEMINI_API_KEYS=...) and re-run."
        ) from last_error

    raise last_error

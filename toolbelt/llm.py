# toolbelt/llm.py
import os, requests, logging
log = logging.getLogger("llm")

def generate(prompt: str, model=None):
    provider = os.getenv("AI_PROVIDER", "ollama")
    model = model or os.getenv("AI_MODEL", "tinyllama")
    endpoint = os.getenv("AI_ENDPOINT", "http://localhost:11434/api/generate")

    if provider == "ollama":
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0}  # <— add this
        }
        r = requests.post(endpoint, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        return (data.get("response") or "").strip()
    else:
        raise ValueError(f"Unknown provider: {provider}")

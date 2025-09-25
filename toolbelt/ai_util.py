# read ai config with sensible defaults
from toolbelt.config import load_config

def get_ai_cfg(env: str):
    cfg = load_config()
    ai = (cfg["envs"].get(env, {}).get("ai", {})) or {}
    return {
        "provider": ai.get("provider", "ollama"),
        "model": ai.get("model", "tinyllama"),
        "endpoint": ai.get("endpoint", "http://localhost:11434/api/generate"),
    }

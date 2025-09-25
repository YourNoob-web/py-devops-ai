# toolbelt/config.py
import os
import yaml
from typing import Any, Dict
from dotenv import load_dotenv

load_dotenv()

def _expand_env(obj: Any) -> Any:
    """Recursively expand ${ENV_VAR} in strings; keep other types unchanged."""
    if isinstance(obj, dict):
        return {k: _expand_env(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_env(v) for v in obj]
    if isinstance(obj, str):
        return os.path.expandvars(obj)
    return obj

def load_config(path: str = "config.yaml") -> Dict[str, Any]:
    # 1) read YAML safely
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    # 2) validate top-level shape
    if "envs" not in cfg or not isinstance(cfg["envs"], dict):
        raise ValueError("config.yaml must have a top-level 'envs' mapping")

    # 3) expand ${VAR} placeholders recursively per env, skipping bad blocks
    envs_expanded: Dict[str, Any] = {}
    for env_name, values in cfg["envs"].items():
        if isinstance(values, dict):
            envs_expanded[env_name] = _expand_env(values)
        else:
            # Keep as-is (or empty dict) instead of crashing
            envs_expanded[env_name] = {}

    cfg["envs"] = envs_expanded

    # 4) inject AWS defaults (can be overridden by .env)
    cfg["aws"] = {
        "profile": os.getenv("AWS_PROFILE", "default"),
        "region": os.getenv("AWS_REGION", "us-west-2"),
    }

    return cfg

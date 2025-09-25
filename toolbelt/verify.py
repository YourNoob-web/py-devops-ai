# toolbelt/verify.py
from typing import List, Optional, Dict
import requests

from toolbelt.llm import generate
from toolbelt.config import load_config

def verify_env(env: str, urls: Optional[List[str]] = None) -> Dict:
    """
    Fetch a few endpoints for env and compute PASS/FAIL deterministically.
    LLM is only used to produce a short human reason.
    Returns: {"ok": bool, "verdict": "PASS|FAIL", "reason": str, "checks": [...]} 
    """
    cfg = load_config()
    host = cfg["envs"][env]["ec2_host"]
    ai_cfg = (cfg["envs"][env].get("ai") or {})
    model = ai_cfg.get("model")  # falls back to .env in llm.generate if None

    # default endpoints
    urls = urls or ["/", "/health"]

    # 1) HTTP checks
    checks: List[Dict] = []
    for path in urls:
        url = path if path.startswith("http") else f"http://{host}{path}"
        try:
            r = requests.get(url, timeout=5)
            checks.append({"url": url, "status": r.status_code, "ok": r.ok})
        except requests.RequestException as e:
            checks.append({"url": url, "status": None, "ok": False, "error": str(e)})

    # 2) Deterministic verdict
    all_ok = all(c.get("ok") for c in checks)
    verdict = "PASS" if all_ok else "FAIL"

    # 3) Concise reason via LLM (no control over verdict)
    lines = [f"{c['url']} -> {c['status']}" for c in checks]
    prompt = (
        f"The computed verdict is {verdict}.\n"
        "Write ONE short reason consistent with that verdict.\n"
        "Rules: max 120 characters, no bullet points, no quotes, no extra text.\n"
        + "\n".join(lines)
    )
    reason = (generate(prompt, model=model) or "").strip()
    reason = reason.splitlines()[0].strip().strip('"').strip("'")[:120]

    return {"ok": all_ok, "verdict": verdict, "reason": reason, "checks": checks}

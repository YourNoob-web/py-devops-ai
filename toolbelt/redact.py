# toolbelt/redact.py
import os, re
from typing import List

_DEFAULT_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",                 # AWS access key id
    r"ghp_[A-Za-z0-9]{36}",              # GitHub PAT
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",  # emails
    r"\b[0-9a-f]{32,64}\b",              # long hex blobs
]

def _compile_patterns() -> List[re.Pattern]:
    env = os.getenv("REDACT_PATTERNS", "")
    extra = [p.strip() for p in env.split(",") if p.strip()]
    allp = _DEFAULT_PATTERNS + extra
    return [re.compile(p) for p in allp]

_PATTERNS = _compile_patterns()

def redact(text: str) -> str:
    out = text
    for rx in _PATTERNS:
        out = rx.sub("***REDACTED***", out)
    return out

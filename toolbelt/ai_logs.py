from toolbelt.llm import generate
from toolbelt.config import load_config
# or: from toolbelt.ai_util import get_ai_cfg

def summarize_logs(env: str, container="pydevops", since="30m", tail=1000) -> dict:
    ...
    ai_model = get_ai_cfg(env)["model"]

    raw = generate(prompt, max_tokens=400, temperature=0.2, model=ai_model)
    ...

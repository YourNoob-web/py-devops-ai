from toolbelt.llm import generate
# ADD:
from toolbelt.config import load_config
# or: from toolbelt.ai_util import get_ai_cfg

def score_risk(ref: str = "main..HEAD", env: str = "staging") -> dict:
    ...
    # get model from config
    ai_model = get_ai_cfg(env)["model"]  # tinyllama by default

    raw = generate(prompt, max_tokens=400, temperature=0.2, model=ai_model)
    ...

"""Optional AI page reader. The app works without any key."""
import os

CANDIDATES = [
    ("OpenAI", "OPENAI_API_KEY", None, ["gpt-4o-mini", "gpt-4.1-mini", "gpt-3.5-turbo"]),
    ("Together", "TOGETHER_API_KEY", "https://api.together.xyz/v1",
     ["meta-llama/Llama-3.3-70B-Instruct-Turbo", "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"]),
]


def _key(name, secrets):
    try:
        if name in secrets:
            return secrets[name]
    except Exception:
        pass
    return os.environ.get(name)


def available_keys(secrets):
    return [prov for prov, env, _, _ in CANDIDATES if _key(env, secrets)]


def find_working_model(secrets):
    """Try each provider and model with a tiny request. Returns (provider, model, client) or None, plus a log."""
    log = []
    try:
        from openai import OpenAI
    except ImportError:
        return None, ["openai package not installed"]
    for prov, env, base, models in CANDIDATES:
        key = _key(env, secrets)
        if not key:
            log.append(f"{prov}: no key set")
            continue
        client = OpenAI(api_key=key, base_url=base, timeout=15) if base else OpenAI(api_key=key, timeout=15)
        for m in models:
            try:
                client.chat.completions.create(model=m, messages=[{"role": "user", "content": "Reply OK"}], max_tokens=3)
                log.append(f"{prov}: {m} works")
                return (prov, m, client), log
            except Exception as e:
                log.append(f"{prov}: {m} failed ({type(e).__name__})")
    return None, log

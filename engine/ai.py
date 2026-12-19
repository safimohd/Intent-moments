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


PREFER = ["gpt-5.4-nano", "nano", "luna", "gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1-nano", "gpt-5-mini", "gpt-5-nano", "gpt-4o",
          "llama-3.3-70b", "llama-3.1-8b", "llama-4", "qwen", "mistral", "deepseek-v3", "gemma"]
SKIP = ["embed", "whisper", "tts", "dall-e", "image", "audio", "realtime", "moderation", "transcribe",
        "search", "vision", "guard", "rerank", "flux", "stable", "instruct-v0", "base", "-reasoning", "o1", "o3"]


def _short(e):
    msg = str(getattr(e, "message", "") or e)
    return f"{type(e).__name__}: {msg[:160]}"


def _list_ids(key, base):
    """Read the model list straight from the API (Together returns a bare list, OpenAI a data wrapper)."""
    import json
    import urllib.request
    url = (base or "https://api.openai.com/v1").rstrip("/") + "/models"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "intent-moments"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.loads(r.read().decode())
    items = body.get("data", []) if isinstance(body, dict) else body
    out = []
    for it in items:
        if isinstance(it, dict) and it.get("id"):
            if it.get("type") not in (None, "chat", "language"):
                continue
            out.append(it["id"])
    return out


def _ranked(key, base, fallback):
    """Ask the key which models it can use, then rank chat models by preference."""
    try:
        ids = _list_ids(key, base)
    except Exception as e:
        return fallback, f"could not list models ({_short(e)})"
    chat = [i for i in ids if not any(k in i.lower() for k in SKIP)]
    ranked = []
    for pref in PREFER:
        ranked += [i for i in chat if pref in i.lower() and i not in ranked]
    ranked += [i for i in chat if i not in ranked]
    ranked = ranked[:5]
    if ranked:
        note = f"{len(ids)} models on this key, trying {', '.join(ranked)}"
    else:
        note = f"{len(ids)} models on this key, none are chat models: {', '.join(ids[:8])}"
    return ranked, note


def find_working_model(secrets):
    """List the models each key can use, then try them with a tiny request.
    Returns ((provider, model, client) or None, log)."""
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
        key = str(key).strip().strip('"').strip("'")
        kw = {"api_key": key, "timeout": 45}
        if base:
            kw["base_url"] = base
        client = OpenAI(**kw)
        to_try, note = _ranked(key, base, models)
        log.append(f"{prov}: {note}")
        for m in to_try:
            try:
                client.chat.completions.create(model=m, messages=[{"role": "user", "content": "Reply OK"}])
                log.append(f"{prov}: {m} works")
                return (prov, m, client), log
            except Exception as e:
                log.append(f"{prov}: {m} failed ({_short(e)})")
    return None, log

"""Signal 2: referral intelligence. How did the reader arrive?"""

SOURCES = {
    # Scored by HOW the reader arrived, not by platform. Bases are starting values,
    # calibrated per vertical in the shadow test from CTR and conversion by arrival type.
    "Clicked an ad (paid social or search)": {"type": "Paid ad click", "header": "https://l.instagram.com/", "how": "Referer + utm_medium=paid_social or cpc in the landing URL", "base": 85},
    "ChatGPT / Perplexity answer": {"type": "AI assistant", "header": "https://chatgpt.com/", "how": "Referer chatgpt.com or utm_source=chatgpt.com", "base": 85},
    "Google (search or AI Overview)": {"type": "Search", "header": "https://www.google.com/", "how": "Referer google.com (query hidden)", "base": 70},
    "Bing search": {"type": "Search", "header": "https://www.bing.com/", "how": "Referer bing.com (query hidden)", "base": 70},
    "Email newsletter": {"type": "Newsletter", "header": "https://mail.google.com/", "how": "utm_medium=email in the landing URL", "base": 55},
    "Instagram / Facebook post (organic scroll)": {"type": "Organic social", "header": "https://l.instagram.com/", "how": "Referer instagram or facebook, no paid tag", "base": 25},
    "WhatsApp forward": {"type": "Social", "header": "(none, app traffic)", "how": "Nothing sent by the app", "base": None},
    "Typed URL / no referrer": {"type": "Direct or unknown", "header": "(none)", "how": "Nothing sent", "base": None},
}

BUYING_WORDS = ["best", "vs", "compare", "price", "buy", "book", "apply", "cheapest", "review",
                "which", "top", "emi", "plans", "itinerary", "hotels", "deal"]


def score_referral(source, topic="", page_vertical_words=()):
    src = SOURCES[source]
    out = {
        "source": source,
        "type": src["type"],
        "header": src["header"],
        "topic": topic.strip() or None,
        "present": src["base"] is not None,
    }
    if src["base"] is None:
        out.update(score=None, reason="No referrer header, so this signal is missing")
        return out
    score = src["base"]
    reason = f"{src['type']} referral (base {src['base']})"
    t = topic.lower()
    if t:
        buying = [w for w in BUYING_WORDS if w in t.split() or f" {w} " in f" {t} "]
        if buying:
            score += 8
            reason += f", buying words in topic: {', '.join(buying[:3])}"
        if any(w in t for w in page_vertical_words):
            score += 4
            reason += ", topic matches the page"
    out.update(score=min(score, 98), reason=reason)
    return out

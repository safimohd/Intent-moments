"""Signal 1: page semantics. What is the reader reading?"""
import json
import re

STAGE_BASE = {"Awareness": 25, "Consideration": 58, "Decision": 82}

VERTICAL_WORDS = {
    "Finance": ["sip", "mutual fund", "fund", "loan", "credit card", "invest", "tax", "insurance", "stock",
                "sensex", "nifty", "emi", "interest rate", "savings", "fd", "ppf", "elss", "bank"],
    "Auto": ["car", "suv", "ev", "electric", "mileage", "variant", "on-road", "engine", "hatchback",
             "sedan", "test drive", "bike", "scooter", "charging"],
    "Travel": ["trip", "itinerary", "hotel", "flight", "beach", "visa", "resort", "holiday", "travel",
               "booking", "stay", "airport", "tour"],
    "Education": ["cat", "iim", "mba", "exam", "cutoff", "percentile", "admission", "college", "course", "gmat",
                  "syllabus", "mock", "b-school", "entrance", "degree", "university"],
    "Tech": ["phone", "laptop", "smartphone", "processor", "gadget", "app", "software", "camera", "5g", "tablet"],
    "Health": ["health", "doctor", "fitness", "diet", "hospital", "disease", "symptom", "weight", "medical", "protein"],
    "Real Estate": ["flat", "apartment", "property", "home loan", "bhk", "rent", "real estate", "plot", "builder"],
    "Jobs": ["job", "salary", "resume", "interview", "career", "hiring", "recruiter", "placement", "role"],
    "Food": ["recipe", "restaurant", "food", "biryani", "dinner", "cook", "dish", "cafe", "meal"],
}
DECISION_WORDS = ["best", " vs ", "versus", "compare", "comparison", "which", "price", "verdict", "buy",
                  "book", "cheapest", "top ", "review", "pick", "budget", "emi", "variant", "on-road"]
CONSIDERATION_WORDS = ["how to", "guide", "explained", "worth", "cost", "calculator", "should you", "pros and cons",
                       "criteria", "eligibility", "cutoff", "requirements", "fees", "selection"]

# Finance pages carry a finer topic tag, so a SIP page only gets investing ads and a loan page only loan ads.
LOAN_WORDS = ["loan", "emi", "credit card", "bank account", "savings account", "debit card", "credit score",
              "borrow", "interest rate", "fd", "fixed deposit", "account"]
INVEST_WORDS = ["sip", "mutual fund", "fund", "invest", "investing", "stock", "sensex", "nifty", "elss", "ppf",
                "returns", "portfolio", "equity", "tax saver", "factsheet", "market"]


def finance_topic(text):
    blob = f" {text} ".lower()
    loan = sum(_count(blob, w) for w in LOAN_WORDS)
    inv = sum(_count(blob, w) for w in INVEST_WORDS)
    return "Loans & Banking" if loan > inv else "Investing"


def page_topic(profile):
    """Topic tag the ad server filters on before the score is used."""
    if profile.get("vertical") != "Finance":
        return None
    return profile.get("topic") or finance_topic(profile.get("subtopic", ""))


LLM_PROMPT = """You classify a publisher web page for contextual advertising.
Return only JSON with keys:
vertical (one of Finance, Auto, Travel, Education, Tech, Health, Real Estate, Jobs, Food, Other),
subtopic (3 to 6 words),
stage (Awareness, Consideration or Decision: how close a reader of this page is to a purchase),
depth (Light, Medium or Deep),
reason (one short sentence).
Page text:
"""


def _depth_from_text(text):
    words = len(text.split())
    if words > 350:
        return "Deep", 6
    if words > 120:
        return "Medium", 0
    return "Light", -8


def _count(blob, word):
    w = word.strip()
    return len(re.findall(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", blob))


def classify_keywords(text, title=""):
    blob = f" {title} {text} ".lower()
    counts = {v: sum(_count(blob, w) for w in ws) for v, ws in VERTICAL_WORDS.items()}
    vertical = max(counts, key=counts.get) if max(counts.values()) > 0 else "Other"
    dec = sum(_count(blob, w) for w in DECISION_WORDS)
    con = sum(_count(blob, w) for w in CONSIDERATION_WORDS)
    stage = "Decision" if dec >= 3 else "Consideration" if (dec + con) >= 2 else "Awareness"
    depth, adj = _depth_from_text(text)
    top = sorted(VERTICAL_WORDS.get(vertical, []), key=lambda w: -_count(blob, w))[:1]
    word = top[0].strip() if top else "general"
    word = word.upper() if word in ("sip", "ev", "emi", "fd", "ppf", "elss", "suv", "cat", "iim", "mba", "gmat", "bhk", "5g") else word
    noun = {"Decision": "comparison", "Consideration": "guide", "Awareness": "news and stories"}[stage]
    subtopic = f"{word} {noun}"
    subtopic = subtopic[0].upper() + subtopic[1:]
    return {
        "vertical": vertical,
        "subtopic": subtopic,
        "stage": stage,
        "depth": depth,
        "page_score": max(5, min(95, STAGE_BASE[stage] + adj)),
        "topic": finance_topic(blob) if vertical == "Finance" else None,
        "method": "Keyword reader",
        "reason": f"{dec} buying words and {con} research words found",
    }


def classify_llm(text, client, model, title=""):
    msgs = [{"role": "user", "content": LLM_PROMPT + (title + "\n" + text)[:6000]}]
    try:
        resp = client.chat.completions.create(model=model, messages=msgs, temperature=0, max_tokens=300)
    except Exception:
        # Newer reasoning models reject temperature and max_tokens
        resp = client.chat.completions.create(model=model, messages=msgs)
    raw = resp.choices[0].message.content
    m = re.search(r"\{.*\}", raw, re.S)
    data = json.loads(m.group(0))
    stage = data.get("stage", "Awareness")
    if stage not in STAGE_BASE:
        stage = "Awareness"
    depth = data.get("depth", "Medium")
    adj = {"Deep": 6, "Medium": 0, "Light": -8}.get(depth, 0)
    vertical = data.get("vertical", "Other")
    if vertical not in VERTICAL_WORDS:
        vertical = "Other"
    return {
        "vertical": vertical,
        "subtopic": data.get("subtopic", "general content"),
        "stage": stage,
        "depth": depth,
        "page_score": max(5, min(95, STAGE_BASE[stage] + adj)),
        "topic": finance_topic(data.get("subtopic", "") + " " + title + " " + text[:3000]) if vertical == "Finance" else None,
        "method": f"AI reader ({model})",
        "reason": data.get("reason", ""),
    }


def profile_from_article(article):
    return {
        "vertical": article["vertical"],
        "subtopic": article["subtopic"],
        "stage": article["stage"],
        "depth": article["depth"],
        "page_score": article["page_score"],
        "topic": finance_topic(article["subtopic"] + " " + article.get("title", "")) if article["vertical"] == "Finance" else None,
        "method": "Page Profile Store (built at crawl time)",
        "reason": "",
    }

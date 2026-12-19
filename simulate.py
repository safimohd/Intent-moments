"""Synthetic traffic for the advertiser and publisher views. All numbers are simulated."""
import random

import pandas as pd

from engine import ARTICLES, SITE_PAGES
from engine.auction import run_auction
from engine.page import profile_from_article
from engine.score import run

SOURCE_MIX = [
    ("Google (search or AI Overview)", 0.34),
    ("ChatGPT / Perplexity answer", 0.08),
    ("Facebook / Instagram post", 0.18),
    ("Email newsletter", 0.07),
    ("WhatsApp forward", 0.10),
    ("Typed URL / no referrer", 0.23),
]
CTR_BY_STAGE = {"Browsing": 0.0030, "Researching": 0.0085, "Ready to act": 0.0210}


def _prior_pages(rng, vertical):
    n = rng.choices([0, 1, 2, 3], weights=[0.5, 0.25, 0.15, 0.10])[0]
    same = [p for p, v in SITE_PAGES.items() if v["vertical"] == vertical]
    other = [p for p, v in SITE_PAGES.items() if v["vertical"] != vertical]
    focus = rng.random() < 0.65
    pool = same if focus else other
    return rng.sample(pool, min(n, len(pool)))


def simulate(n=8000, seed=7):
    rng = random.Random(seed)
    srcs, wts = zip(*SOURCE_MIX)
    arts = list(ARTICLES.values())
    rows = []
    for _ in range(n):
        art = rng.choice(arts)
        prof = profile_from_article(art)
        src = rng.choices(srcs, weights=wts)[0]
        prior = _prior_pages(rng, art["vertical"])
        r = run(prof, src, "", prior)
        a = run_auction(art["vertical"], r["score"], r["confidence"])
        w = a["winner"]
        rows.append({
            "article": art["title"],
            "vertical": art["vertical"],
            "source": src,
            "score": r["score"],
            "stage": r["stage"],
            "confidence": r["confidence"],
            "winner": w["advertiser"] if w else "Unfilled",
            "winner_vertical": w["vertical"] if w else None,
            "scored_cpm": a["price_cpm"],
            "flat_cpm": a["flat_cpm"],
            "ctr": CTR_BY_STAGE[r["stage"]],
        })
    return pd.DataFrame(rows)

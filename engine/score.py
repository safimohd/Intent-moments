"""Scoring service: three signals into one 0 to 100 Intent Moment Score."""
import time

from engine.page import VERTICAL_WORDS
from engine.referral import score_referral
from engine.session import score_session

WEIGHTS = {"page": 0.4, "referral": 0.3, "session": 0.3}


def stage_for(score):
    if score >= 71:
        return "Ready to act"
    if score >= 41:
        return "Researching"
    return "Browsing"


JOURNEY_BOOST = {1: 6, 2: 12}  # 3 or more related pages: +15


def combine(page, ref, ses):
    """Page and arrival make the base score. The journey is a pure bonus: related pages
    earlier in this visit add points; no pages or unrelated pages never lower the score."""
    parts = {"page": page["page_score"]}
    if ref["present"]:
        parts["referral"] = ref["score"]
    total_w = sum(WEIGHTS[k] for k in parts)
    contrib = {k: WEIGHTS[k] * v / total_w for k, v in parts.items()}
    base = sum(contrib.values())
    n_rel = ses.get("related", 0)
    boost = JOURNEY_BOOST.get(n_rel, 15) if n_rel > 0 else 0
    if boost:
        contrib["journey boost"] = boost
    score = min(100, round(base + boost))
    present = 1 + int(ref["present"]) + int(n_rel > 0)
    confidence = {3: "High", 2: "Medium", 1: "Low"}[present]
    return score, contrib, confidence, present


def run(page_profile, source, topic, prior_pages, extra_pages=None):
    """Run one ad request through the engine, timing each step."""
    timings = {}
    t0 = time.perf_counter()
    page = dict(page_profile)
    timings["Read the page"] = time.perf_counter() - t0

    t1 = time.perf_counter()
    ref = score_referral(source, topic, VERTICAL_WORDS.get(page["vertical"], []))
    timings["Read the arrival"] = time.perf_counter() - t1

    t2 = time.perf_counter()
    ses = score_session(prior_pages, page["vertical"], extra_pages)
    timings["Read the journey"] = time.perf_counter() - t2

    t3 = time.perf_counter()
    score, contrib, confidence, n_signals = combine(page, ref, ses)
    stage = stage_for(score)
    reasons = [
        f"Page: {page['subtopic']}, {page['stage'].lower()} stage ({page['page_score']}/100)",
        f"Arrival: {ref['reason']}" + (f" ({ref['score']}/100)" if ref["present"] else ""),
        (f"Journey: {ses['reason']}: bonus +{contrib.get('journey boost', 0)}" if ses["related"]
         else "Journey: no related pages earlier in this visit, so no bonus (and no penalty)"),
    ]
    if not ref["present"]:
        reasons.append("Referrer missing: weights re-balanced over the other two signals, confidence lowered")
    timings["Score"] = time.perf_counter() - t3

    return {
        "page": page,
        "referral": ref,
        "session": ses,
        "score": score,
        "stage": stage,
        "confidence": confidence,
        "signals": n_signals,
        "contrib": contrib,
        "reasons": reasons,
        "timings": timings,
    }

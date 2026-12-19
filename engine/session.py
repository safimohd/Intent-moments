"""Signal 3: session journey. What did the reader read before, in this visit only?"""
from engine import SITE_PAGES


def score_session(prior_page_ids, vertical, extra=None):
    """extra: pages typed in by the user, as dicts with title and vertical."""
    prior = [SITE_PAGES[p] for p in prior_page_ids if p in SITE_PAGES] + list(extra or [])
    related = [p for p in prior if p["vertical"] == vertical]
    n = len(related)
    if not prior:
        score, reason = 10, "First page of the visit"
    elif n == 0:
        score, reason = 25, f"{len(prior)} earlier page(s), none on this topic"
    elif n == 1:
        score, reason = 62, "1 related page earlier in this visit"
    elif n == 2:
        score, reason = 93, "2 related pages earlier in this visit: research mode"
    else:
        score, reason = 96, f"{n} related pages earlier in this visit: deep research mode"
    return {
        "score": score,
        "present": len(prior) > 0,
        "related": n,
        "pages": [p["title"] for p in prior],
        "reason": reason,
    }

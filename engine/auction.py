"""Mock first-price auction: intent deals compete for the impression."""
import time

from engine import ADS

CATEGORY_CPM = {"Finance": 95, "Auto": 85, "Travel": 75, "Education": 80, "Tech": 70, "Health": 65,
                "Real Estate": 90, "Jobs": 60, "Food": 50, "Other": 55}


def eligible(ad, vertical, score, confidence, topic=None):
    if ad["vertical"] not in (vertical, "Any"):
        return False
    if topic and ad.get("topic") and ad["topic"] != topic:
        return False
    if score < ad["min_score"]:
        return False
    if ad["min_score"] >= 71 and confidence == "Low":
        return False
    return True


def bid_for(ad, score):
    """Intent buyers bid on expected value: their bid rises with the score.
    Open contextual buyers (min_score 0) ignore the score and bid flat."""
    if ad["min_score"] == 0:
        return ad["bid_cpm"]
    return round(ad["bid_cpm"] * (0.85 + 0.30 * score / 100))


def page_matched_ad(vertical, topic=None):
    """Without Intent Moments: the highest bidder that fits the page tag wins, same ad for every reader."""
    fits = [a for a in ADS if a["vertical"] == vertical and not (topic and a.get("topic") and a["topic"] != topic)]
    return max(fits, key=lambda a: a["bid_cpm"]) if fits else None


def run_auction(vertical, score, confidence, floor_on=True, topic=None):
    t = time.perf_counter()
    bids = [dict(a, base_bid=a["bid_cpm"], bid_cpm=bid_for(a, score))
            for a in ADS if eligible(a, vertical, score, confidence, topic)]
    bids.sort(key=lambda a: -a["bid_cpm"])
    floor = CATEGORY_CPM.get(vertical, 55) if (floor_on and score >= 80 and confidence != "Low") else 0
    winner = None
    price = 0
    if bids and bids[0]["bid_cpm"] >= floor:
        winner = bids[0]
        price = winner["bid_cpm"]
    return {
        "winner": winner,
        "price_cpm": price,
        "bids": bids,
        "floor": floor,
        "flat_cpm": CATEGORY_CPM.get(vertical, 55),
        "ms": time.perf_counter() - t,
    }

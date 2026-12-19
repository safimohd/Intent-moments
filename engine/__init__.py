import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


ARTICLES = {a["id"]: a for a in load("articles.json")}
SITE_PAGES = {p["id"]: p for p in load("site_pages.json")}
ADS = load("ads.json")

import html
from pathlib import Path
import time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine import ARTICLES, SITE_PAGES
from engine.ai import available_keys, find_working_model
from engine import ADS
from engine.auction import CATEGORY_CPM, page_matched_ad, run_auction
from engine.creative import ad_html
from engine.page import classify_keywords, classify_llm, page_topic, profile_from_article
from engine.referral import SOURCES
from engine.score import WEIGHTS, run, stage_for
from simulate import CTR_BY_STAGE, simulate

st.set_page_config(page_title="Intent Moments | Prototype", page_icon="🎯", layout="wide", initial_sidebar_state="collapsed")

PURPLE, PINK, LAV, CHARCOAL, GRAY = "#7C4DD6", "#E21B6F", "#F3EFFC", "#1E1E2A", "#6B6B78"
STAGE_COL = {"Browsing": "#B79BF0", "Researching": "#7C4DD6", "Ready to act": "#E21B6F"}
esc = html.escape

st.markdown(
    f"""
<style>
.block-container {{padding-top: 1.6rem; padding-bottom: 2rem;}}
h1, h2, h3 {{color: {CHARCOAL};}}
.im-title {{font-size: 2.3rem; font-weight: 800; margin-bottom: 0;}}
.im-tag {{color: {PURPLE}; font-size: 1.15rem; font-weight: 700; margin-top: -4px;}}
.im-note {{color: {GRAY}; font-size: 0.85rem;}}
.im-head {{background: {PINK}; color: white; font-weight: 700; border-radius: 999px; padding: 6px 18px;
           display: inline-block; margin: 6px 0 10px 0; letter-spacing: .3px;}}
.im-card {{background: {LAV}; border-radius: 14px; padding: 14px 18px; margin-bottom: 10px; min-height: 140px;}}
.im-article {{border: 1px solid #E4DCF6; border-radius: 12px; padding: 14px 18px; background: white;}}
.im-article .site {{color: {GRAY}; font-size: .8rem;}}
.im-article .t {{font-weight: 750; font-size: 1.1rem; margin: 2px 0 6px 0;}}
.im-ad {{border: 2px solid {PINK}; border-radius: 12px; padding: 12px 16px; background: #FFF6FA;}}
.im-ad .lbl {{font-size: .7rem; color: {GRAY}; letter-spacing: 1px;}}
.im-ad .adv {{font-weight: 800; color: {PINK};}}
.im-ad .hl {{font-weight: 750; font-size: 1.05rem;}}
.im-chip {{display: inline-block; background: #E6DFFA; color: {PURPLE}; border-radius: 999px; padding: 2px 10px;
           font-size: .8rem; font-weight: 600; margin: 2px 4px 2px 0;}}
.im-stage {{font-weight: 800; font-size: 1.2rem;}}
.im-big {{font-size: 2rem; font-weight: 800;}}
.im-muted {{color: {GRAY};}}
.im-guide {{border-left: 4px solid {PINK}; background: #FFF6FA; border-radius: 8px; padding: 10px 14px; margin: 4px 0 14px 0;
             font-size: .95rem; color: {CHARCOAL};}}
.im-guide .g {{font-size: .7rem; letter-spacing: 1.2px; color: {PINK}; font-weight: 800; display:block; margin-bottom: 2px;}}
.im-step {{background: {LAV}; border-radius: 14px; padding: 12px 14px; height: 100%; min-height: 150px;}}
.im-step .n {{background: {PURPLE}; color: white; border-radius: 999px; width: 26px; height: 26px; display: inline-flex;
              align-items: center; justify-content: center; font-weight: 800; font-size: .85rem; margin-right: 6px;}}
.im-step .h {{font-weight: 800; color: {CHARCOAL};}}
.im-step .b {{font-size: .88rem; color: {CHARCOAL}; margin-top: 6px;}}
.im-strip {{margin-top: 14px; background: {PURPLE}; color: white; border-radius: 10px; padding: 10px 16px; font-weight: 700; text-align: center;}}
</style>
""",
    unsafe_allow_html=True,
)


# ---------- helpers ----------
def guide(text, label="HOW TO READ THIS"):
    st.markdown(f'<div class="im-guide"><span class="g">{label}</span>{text}</div>', unsafe_allow_html=True)


def head(label):
    st.markdown(f'<div class="im-head">{esc(label)}</div>', unsafe_allow_html=True)


def gauge(score, stage, height=210):
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"font": {"size": 46, "color": PINK if score >= 71 else PURPLE}},
        gauge={
            "axis": {"range": [0, 100], "tickvals": [0, 40, 70, 100], "tickfont": {"size": 11}},
            "bar": {"color": CHARCOAL, "thickness": 0.18},
            "steps": [
                {"range": [0, 40], "color": "#E6DFFA"},
                {"range": [40, 70], "color": "#B79BF0"},
                {"range": [70, 100], "color": "#F08DB8"},
            ],
        },
    ))
    fig.update_layout(height=height, margin=dict(l=35, r=35, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def signal_bars(res):
    rows = [("Page", res["page"]["page_score"], True),
            ("Referral", res["referral"]["score"] or 0, res["referral"]["present"]),
            ("Session", res["session"]["score"], res["session"]["related"] > 0)]
    fig = go.Figure()
    for name, val, present in rows:
        fig.add_bar(y=[name], x=[val], orientation="h", marker_color=PURPLE if present else "#D9D6E0",
                    text=[f"{val}" if present else ("skipped" if name == "Session" else "missing")], textposition="outside", showlegend=False)
    fig.update_layout(height=150, margin=dict(l=10, r=30, t=5, b=5), xaxis=dict(range=[0, 110], visible=False),
                      yaxis=dict(autorange="reversed"), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      bargap=0.35)
    return fig


def article_card(title, site, body, profile=None):
    chips = ""
    if profile:
        chips = (f'<span class="im-chip">{esc(profile["vertical"])}</span>'
                 f'<span class="im-chip">{esc(profile["subtopic"])}</span>'
                 f'<span class="im-chip">{esc(profile["stage"])} stage</span>')
    st.markdown(
        f'<div class="im-article"><div class="site">{esc(site)}</div><div class="t">{esc(title)}</div>'
        f'<div class="im-muted" style="font-size:.9rem">{esc(body[:260])}{"..." if len(body) > 260 else ""}</div>'
        f'<div style="margin-top:8px">{chips}</div></div>',
        unsafe_allow_html=True,
    )


def ad_card(auc):
    w = auc["winner"]
    if not w:
        st.markdown('<div class="im-ad"><div class="lbl">NO AD</div>No eligible bid cleared the floor.</div>',
                    unsafe_allow_html=True)
        return
    lift = (auc["price_cpm"] / auc["flat_cpm"] - 1) * 100
    st.markdown(
        f'<div class="im-ad"><div class="lbl">AD SERVED &middot; {esc(w["deal"]).upper()}</div>'
        f'<div class="adv">{esc(w["advertiser"])}</div><div class="hl">{esc(w["headline"])}</div>'
        f'<div class="im-muted">{esc(w["line"])}</div>'
        f'<div style="margin-top:8px"><b>CPM paid: Rs {w["bid_cpm"]}</b> '
        f'<span class="im-muted">vs Rs {auc["flat_cpm"]} for the same "{esc(w["vertical"] if w["vertical"] != "Any" else "run-of-site")}" impression without Intent Moments '
        f'({lift:+.0f}%)</span></div></div>',
        unsafe_allow_html=True,
    )


def result_block(res, auc, compact=False):
    st.plotly_chart(gauge(res["score"], res["stage"], 190 if compact else 220), width="stretch",
                    config={"displayModeBar": False}, key=f"g{id(res)}")
    conf_col = {"High": PURPLE, "Medium": "#A78BEC", "Low": GRAY}[res["confidence"]]
    st.markdown(
        f'<div style="text-align:center;margin-top:-14px"><span class="im-stage" style="color:{STAGE_COL[res["stage"]]}">'
        f'{res["stage"]}</span> &nbsp;|&nbsp; Confidence: <b style="color:{conf_col}">{res["confidence"]}</b> '
        f'<span class="im-muted">({res["signals"]} of 3 signals)</span></div>',
        unsafe_allow_html=True,
    )
    st.plotly_chart(signal_bars(res), width="stretch", config={"displayModeBar": False}, key=f"b{id(res)}")
    with st.expander("Why this score", expanded=not compact):
        for r in res["reasons"]:
            st.markdown(f"- {esc(r)}")
        c = res["contrib"]
        st.markdown(
            "<span class='im-muted'>Score = " + " + ".join(f"{k} {v:.1f}" for k, v in c.items()) +
            f" = <b>{res['score']}</b></span>", unsafe_allow_html=True)
    ad_card(auc)
    if auc["winner"]:
        st.markdown(f'<div style="display:flex;justify-content:center;margin-top:10px">{ad_html(auc["winner"])}</div>',
                    unsafe_allow_html=True)


SITE_NAV = {
    "moneydaily.in": ("#0B3D2E", ["Markets", "Mutual Funds", "Tax", "Loans", "Insurance"]),
    "autowheels.in": ("#7A1F1F", ["New Cars", "Compare", "EV", "Reviews", "Car Loans"]),
    "tripnotes.in": ("#0B4F6C", ["Destinations", "Itineraries", "Deals", "Stays", "Fun"]),
}


def publisher_page(art, src_header, ad=None, waiting=False):
    color, nav = SITE_NAV.get(art["site"], ("#333", ["Home"]))
    paras = [p.strip() + "." for p in art["body"].split(". ") if p.strip()]
    body = "".join(f'<p style="margin:0 0 12px 0">{esc(p.rstrip("."))}.</p>' for p in paras)
    if ad:
        slot = ad_html(ad)
    elif waiting:
        slot = ('<div style="width:300px;height:250px;border:2px dashed #C9BEEB;border-radius:6px;display:flex;align-items:center;'
                'justify-content:center;color:#8A7DB8;font-size:13px;text-align:center;padding:20px">Ad slot 300 x 250<br>'
                'waiting for the ad server</div>')
    else:
        slot = ""
    ref = esc(src_header)
    return f"""
<div style="border:1px solid #DDD;border-radius:10px;overflow:hidden;background:white;font-family:Georgia,serif">
  <div style="background:#F1F1F4;padding:8px 12px;display:flex;align-items:center;gap:10px;font-family:Inter,Arial,sans-serif">
    <span style="color:#FF5F57">&#9679;</span><span style="color:#FEBC2E">&#9679;</span><span style="color:#28C840">&#9679;</span>
    <div style="flex:1;background:white;border-radius:999px;padding:4px 14px;font-size:12px;color:#444">&#128274; {esc(art['url'])}</div>
    <div style="font-size:11px;color:#7C4DD6;background:#EEE8FB;border-radius:999px;padding:3px 10px">Referrer: {ref}</div>
  </div>
  <div style="background:{color};color:white;padding:10px 20px;display:flex;align-items:center;gap:24px;font-family:Inter,Arial,sans-serif">
    <b style="font-size:18px;letter-spacing:.3px">{esc(art['site'])}</b>
    <span style="font-size:13px;opacity:.85">{' &nbsp; '.join(esc(n) for n in nav)}</span>
  </div>
  <div style="display:flex;gap:28px;padding:20px 24px 24px 24px">
    <div style="flex:1;min-width:0">
      <div style="font-family:Inter,Arial,sans-serif;font-size:12px;color:#888">Home &rsaquo; {esc(art['vertical'])}</div>
      <div style="font-size:26px;font-weight:700;line-height:1.25;margin:6px 0 6px 0;color:#111">{esc(art['title'])}</div>
      <div style="font-family:Inter,Arial,sans-serif;font-size:12px;color:#888;margin-bottom:14px">By the {esc(art['site'])} desk &middot; 6 min read</div>
      <div style="font-size:16px;line-height:1.6;color:#222">{body}</div>
      <div style="height:40px;background:linear-gradient(#fff0,#fff);margin-top:-30px;position:relative"></div>
      <div style="height:10px;background:#EEE;border-radius:4px;width:92%;margin:6px 0"></div>
      <div style="height:10px;background:#EEE;border-radius:4px;width:85%;margin:6px 0"></div>
      <div style="height:10px;background:#EEE;border-radius:4px;width:60%;margin:6px 0"></div>
    </div>
    <div style="width:300px;flex:none">
      <div style="font-family:Inter,Arial,sans-serif;font-size:10px;color:#999;letter-spacing:1px;margin-bottom:4px">ADVERTISEMENT</div>
      {slot}
    </div>
  </div>
</div>"""


def serve(profile, source, topic, prior, extra=None):
    t0 = time.perf_counter()
    res = run(profile, source, topic, prior, extra)
    auc = run_auction(profile["vertical"], res["score"], res["confidence"], topic=page_topic(profile))
    res["timings"]["Auction"] = auc["ms"]
    res["total_ms"] = (time.perf_counter() - t0) * 1000
    return res, auc


@st.cache_data(show_spinner=False, max_entries=200)
def read_with_ai(text, title, model, _client):
    return classify_llm(text, _client, model, title)


@st.cache_data(show_spinner=False)
def traffic():
    return simulate()


@st.cache_resource(show_spinner="Connecting the AI page reader...")
def auto_model():
    """Pick a working model once per server start, so visitors get AI without clicking anything."""
    return find_working_model(secrets())


def secrets():
    try:
        return st.secrets
    except Exception:
        return {}


# ---------- sidebar ----------
with st.sidebar:
    st.markdown("### Intent Moments")
    st.caption("Contextual targeting that scores why a reader is here, without third-party cookies or personal data.")
    st.markdown("**How to use**\n1. Live demo: pick a reader, compare Without vs With Intent Moments\n2. Try your own article\n3. Business impact\n4. How it works & privacy\n5. What's next")
    st.divider()
    st.markdown("**AI page reader**")
    keys = available_keys(secrets())
    if not keys:
        st.caption("No API key set. Pasted articles are read by the built-in keyword reader. The demo works fully without AI.")
    else:
        st.caption(f"Keys found: {', '.join(keys)}")
        if "ai" not in st.session_state:
            found, log = auto_model()
            st.session_state["ai"] = found
            st.session_state["ai_log"] = log
        if st.button("Check which AI model works"):
            with st.spinner("Testing models..."):
                found, log = find_working_model(secrets())
            st.session_state["ai"] = found
            st.session_state["ai_log"] = log
        if "ai_log" in st.session_state:
            for line in st.session_state["ai_log"]:
                st.caption(line)
        if st.session_state.get("ai"):
            st.success(f"Using {st.session_state['ai'][1]}")
    st.divider()
    st.caption("Prototype for the Media.net APM case. Articles, ads, CPMs and traffic are simulated. "
               "The scoring, referral parsing, session logic and auction rules are real code.")

# ---------- header ----------
st.markdown('<div class="im-title">Intent Moments</div>', unsafe_allow_html=True)
st.markdown('<div class="im-tag">Read the moment, not just the page.</div>', unsafe_allow_html=True)
st.markdown('<div class="im-note">One page load, three privacy-safe signals, one 0 to 100 score that advertisers can bid on.</div>',
            unsafe_allow_html=True)
st.write("")

STEPS = [
    ("The problem", "Without Intent Moments, the ad server sees only the page tag, like <b>Mutual Funds</b>. Every reader on that page looks the same and gets the same ad at the same price."),
    ("The idea", "On every page load, read three privacy-safe clues: <b>what</b> they are reading, <b>how</b> they arrived, and <b>what they read before</b> on this site."),
    ("The score", "The clues become one <b>Intent Moment Score</b> from 0 to 100: <b>Browsing</b> (0 to 40), <b>Researching</b> (41 to 70), <b>Ready to act</b> (71 to 100)."),
    ("The payoff", "Advertisers bid more for ready readers and pay less per click. Publishers earn more per view. Works with or without an "
                   "audience ID: with one, it tunes the bid to the moment; without one, it is the only intent signal."),
]
with st.expander("▶  New here? Watch the 30-second story", expanded=False):
    st.image(str(Path(__file__).parent / "data" / "story.gif"), width="stretch")
with st.expander("The idea in 4 steps", expanded=False):
    cols = st.columns(4, gap="small")
    for i, (col, (h, b)) in enumerate(zip(cols, STEPS), start=1):
        col.markdown(f'<div class="im-step"><span class="n">{i}</span><span class="h">{h}</span><div class="b">{b}</div></div>',
                     unsafe_allow_html=True)
guide("Tab 1: pick an article and a reader, and watch the ad slot fill live. Switch the ad server between Without and With Intent Moments to compare. "
      "Tab 2 lets you try your own article. Tab 3 shows the money.", "START HERE")

tab_demo, tab_try, tab_biz, tab_hood, tab_next = st.tabs(
    ["1. Live demo", "2. Try your own", "3. Business impact", "4. How it works & privacy", "5. What's next 🚀"])

# ---------- LIVE DEMO ----------
with tab_demo:
    if True:
        guide("Choose an article, a reader and an ad server. The page loads the way the reader sees it while the ad server works, "
              "and the ad slot fills with the ad that won. Switch between <b>Without Intent Moments</b> and <b>With Intent Moments</b> "
              "for the same reader to see the difference, or keep the ad server fixed and change the reader.<br><br>"
              "<b>Reader has an audience ID?</b> Some readers carry an audience ID (a cookie) that tells buyers <i>who</i> they are, "
              "for example \"in-market for mutual funds\". Turn the switch on to see that case: Intent Moments then adjusts the buyer's bid "
              "for <i>this moment</i>, up when the reader is ready, down when they are just browsing. Readers without an ID "
              "(Safari, opt-outs, many apps) give buyers no intent at all, so there the score is the only intent signal.")
        c1, c2, c3 = st.columns([1.35, 1.1, 0.9], gap="medium")
        art_id = c1.selectbox("1. Article", list(ARTICLES), format_func=lambda a: f"{ARTICLES[a]['site']}  |  {ARTICLES[a]['title']}")
        art = ARTICLES[art_id]
        related = [k for k, v in SITE_PAGES.items() if v["vertical"] == art["vertical"] and k != art_id][:2]
        READERS = {
            "Meera: asked ChatGPT, read 2 related pages": ("Meera", "ChatGPT / Perplexity answer", related),
            "Kabir: clicked a newsletter link, first page": ("Kabir", "Email newsletter", []),
            "Arjun: tapped a friend's Instagram post while scrolling, first page": ("Arjun", "Instagram / Facebook post (organic scroll)", []),
            "Riya: clicked an Instagram ad for this topic, first page": ("Riya", "Clicked an ad (paid social or search)", []),
        }
        who = c2.selectbox("2. Reader", list(READERS))
        server = c3.radio("3. Ad server", ["With Intent Moments", "Without Intent Moments (as it works now)"])
        ours = server == "With Intent Moments"
        name, src, prior = READERS[who]
        key = (art_id, who, server)

        prof = profile_from_article(art)
        res, auc = serve(prof, src, "", prior)
        st.session_state["last"] = (res, auc, art["url"])
        # Today: Media.net already matches the ad to the page. Same ad, same price for every reader.
        today_ad = page_matched_ad(art["vertical"], page_topic(prof))
        flat = auc["flat_cpm"]
        ad = auc["winner"] if ours else today_ad

        b1, b2 = st.columns([1, 2.4])
        replay = b1.button("↻  Replay the page load")
        has_id = b2.toggle("Reader has an audience ID (cookie)", value=False,
                           help="Shows how Intent Moments complements audience data when the buyer can recognise the reader.")
        status_box = st.container()
        page_ph = st.empty()
        animate = replay or st.session_state.get("live_key") != key
        if animate:
            page_ph.markdown(publisher_page(art, SOURCES[src]["header"], None, waiting=True), unsafe_allow_html=True)
            if ours:
                steps = [
                    ("Reading the page", f"{prof['vertical']}, {prof['subtopic']}, {prof['stage']} stage: page score {prof['page_score']}"),
                    ("Reading how they arrived", f"Referrer {SOURCES[src]['header']} means {res['referral']['type']}: "
                     + (f"arrival score {res['referral']['score']}" if res['referral']['present'] else "no referrer, weight moved to other signals")),
                    ("Reading the journey this visit", (f"{res['session']['related']} related page(s) earlier in this visit: bonus +{res['contrib'].get('journey boost', 0)}"
                                                        if res['session']['related'] else "No related pages earlier in this visit: no bonus, no penalty")),
                    ("Scoring the moment", f"Intent Moment Score {res['score']}, {res['stage']}, {res['confidence']} confidence"),
                    ("Running the auction", f"{len(auc['bids'])} eligible bids, winner "
                     + (f"{auc['winner']['advertiser']} at Rs {auc['winner']['bid_cpm']} CPM" if auc['winner'] else "none")),
                ]
                done = f"Ad served by Intent Moments. Scoring and auction took {res['total_ms']:.2f} ms of compute"
            else:
                steps = [
                    ("Reading the page", f"Topic: {art['vertical']}, {prof['subtopic']}. The ad is matched to the page."),
                    ("Running the auction", f"Page-relevant ad: {today_ad['advertiser'] if today_ad else 'none'}, about Rs {flat} CPM. "
                     "Nothing tells the auction which readers are close to buying."),
                ]
                done = "Ad served without Intent Moments: fits the page tag, same ad and price for every reader"
            with status_box, st.status(f"Ad request from {art['site']} for {name}...", expanded=True) as stt:
                for h, d in steps:
                    time.sleep(0.6)
                    st.markdown(f"✅ **{h}** &nbsp; <span class='im-muted'>{esc(d)}</span>", unsafe_allow_html=True)
                stt.update(label=done, state="complete", expanded=False)
            st.session_state["live_key"] = key

        page_ph.markdown(publisher_page(art, SOURCES[src]["header"], ad), unsafe_allow_html=True)
        st.write("")
        k1, k2, k3, k4 = st.columns(4)
        if ours:
            k1.metric("Intent Moment Score", res["score"], res["stage"], delta_color="off", delta_arrow="off")
            k2.metric("Ad that won", ad["advertiser"] if ad else "None")
            k3.metric("Advertiser paid (CPM)", f"Rs {ad['bid_cpm']}" if ad else "n/a",
                      f"{(ad['bid_cpm'] / flat - 1) * 100:+.0f}% vs Rs {flat} without Intent Moments" if ad else None)
            k4.metric("Without Intent Moments, every reader sees", today_ad["advertiser"] if today_ad else "n/a",
                      f"at about Rs {flat}, whoever the reader is", delta_color="off", delta_arrow="off")
            msg = "Same article, different moment: the ad and the price follow the reader's intent. Switch to Without Intent Moments to compare."
        else:
            k1.metric("Intent Moment Score", "not used", "page known, moment unknown", delta_color="off", delta_arrow="off")
            k2.metric("Ad shown", ad["advertiser"] if ad else "None")
            k3.metric("Advertiser paid (CPM)", f"Rs {flat}", "one price for every reader", delta_color="off", delta_arrow="off")
            k4.metric("With Intent Moments", auc["winner"]["advertiser"] if auc["winner"] else "n/a",
                      f"{res['stage']} reader, Rs {auc['winner']['bid_cpm']} CPM" if auc["winner"] else None,
                      delta_color="off", delta_arrow="off")
            msg = ("Without Intent Moments the ad already fits the page, but every reader gets it at the same price. The advertiser overpays for casual "
                   "readers and underbids for ready ones. Switch to Intent Moments to see what changes.")
        st.markdown(f'<div class="im-strip">{msg}</div>', unsafe_allow_html=True)

        if has_id:
            SEG = {"Finance": "in-market for mutual funds", "Auto": "in-market for SUVs", "Travel": "planning a beach holiday",
                   "Education": "MBA aspirant", "Tech": "in-market for phones", "Health": "health-conscious",
                   "Real Estate": "home buyer", "Jobs": "job seeker", "Food": "food lover"}
            seg = SEG.get(art["vertical"], "interested in this topic")
            aud_bid = round(flat * 1.15)
            mult = 1.15 if res["score"] >= 71 else (1.0 if res["score"] >= 41 else 0.8)
            combo = round(aud_bid * mult)
            st.write("")
            head("WHEN THE READER HAS AN AUDIENCE ID")
            st.markdown(f'<div class="im-card" style="min-height:0">Audience data says: <b>{esc(name)} is {esc(seg)}</b> '
                        f'(built from the last 30 days). It says <b>who</b> this reader is, not what they are doing <b>right now</b>.</div>',
                        unsafe_allow_html=True)
            a1, a2, a3 = st.columns(3)
            a1.metric("Audience only (without Intent Moments)", f"Rs {aud_bid}", "same bid all month", delta_color="off", delta_arrow="off")
            a2.metric("Audience + Intent Moment", f"Rs {combo}",
                      f"{(mult - 1) * 100:+.0f}% for a {res['stage'].lower()} moment ({res['score']})",
                      delta_color="normal" if mult >= 1 else "inverse")
            a3.metric("Moment multiplier rule", "71+: +15%", "41 to 70: no change, under 41: -20%", delta_color="off", delta_arrow="off")
            st.caption("With an ID, Intent Moments adds 'now' to 'who': the buyer leans in when the reader is ready and saves money "
                       "when they are just browsing. The size of this lift is measured in the A/B test, not assumed.")


with tab_try:
    if True:
        guide("You are the ad server now. Change any of the three clues on the left and watch the score, "
              "the stage and the winning ad change on the right. <b>Try this:</b> switch the referrer to an organic Instagram scroll, "
              "then add two earlier pages on the same topic and watch the score and the bids climb back.", "PLAY WITH IT")
        left, right = st.columns([1, 1.15], gap="large")
        with left:
            head("1. THE PAGE")
            src_mode = st.radio("Page source", ["Pick a sample article", "✨ Paste your own article (AI reads it)"],
                                horizontal=True, label_visibility="collapsed")
            options = {a["title"]: a["id"] for a in ARTICLES.values()}
            if src_mode.startswith("✨"):
                choice = None
            else:
                choice = st.selectbox("Publisher article", list(options))
            if choice is None:
                c_title = st.text_input("Article title", "Best 5G phones under Rs 30,000: our top picks compared")
                c_body = st.text_area("Article text", height=140,
                                      value="We tested twelve phones for a month. Here are the best picks by camera, battery and price, with a verdict for each budget.")
                ai = st.session_state.get("ai")
                use_ai = st.toggle("Read with AI", value=bool(ai), disabled=not ai,
                                   help="Set an API key in Streamlit secrets and click 'Check which AI model works' in the sidebar.")
                page_vertical_words = []
                if use_ai and ai:
                    try:
                        with st.spinner("AI is reading the page..."):
                            prof = read_with_ai(c_body, c_title, ai[1], ai[2])
                    except Exception as e:
                        st.warning(f"AI reader failed ({type(e).__name__}), using the keyword reader instead.")
                        prof = classify_keywords(c_body, c_title)
                else:
                    prof = classify_keywords(c_body, c_title)
                art = {"title": c_title, "site": "your-site.com", "body": c_body, "url": "https://your-site.com/article", "id": "custom"}
            else:
                art = ARTICLES[options[choice]]
                prof = profile_from_article(art)
            article_card(art["title"], art["site"], art["body"], prof)
            st.caption(f"Read by: {prof['method']}" + (f". {prof['reason']}" if prof.get("reason") else ""))

            head("2. HOW THEY ARRIVED")
            src = st.selectbox("Referrer", list(SOURCES), index=0)
            topic = ""
            if SOURCES[src]["type"] in ("Search", "AI assistant"):
                topic = st.text_input("Search topic, only if the referrer carries it (often hidden)", "",
                                      placeholder="e.g. best SIP plans 2027")
            st.caption(f"How we know: {SOURCES[src].get('how', 'Referer header and URL tags')}. No third-party cookie needed.")

            head("3. PAGES THEY OPENED EARLIER IN THIS VISIT")
            st.caption("Before landing on this article, which other pages of the same website did this reader open in this visit? "
                       "Example: Meera read the SIP calculator and ELSS vs PPF on moneydaily.in, then opened this SIP article. "
                       "Two related pages in a row means research mode. Kept only for this visit, cleared when the tab closes.")
            extra = []
            if choice is None:
                prior = []
                st.markdown("Type the titles of up to 3 pages this reader opened before (leave blank if none):")
                for i, ph in enumerate(["e.g. CAT 2027 cutoffs for IIM Ahmedabad", "e.g. Best CAT mock test series compared", ""], start=1):
                    t = st.text_input(f"Earlier page {i}", "", placeholder=ph, key=f"prev_{i}")
                    if t.strip():
                        if use_ai and ai:
                            try:
                                pp = read_with_ai("", t.strip(), ai[1], ai[2])
                            except Exception:
                                pp = classify_keywords("", t.strip())
                        else:
                            pp = classify_keywords("", t.strip())
                        extra.append({"title": t.strip(), "vertical": pp["vertical"]})
                if extra:
                    st.markdown(" ".join(
                        f'<span class="im-chip" style="{"" if e["vertical"] == prof["vertical"] else "background:#EEE;color:#888"}">'
                        f'{esc(e["title"][:40])}: {esc(e["vertical"])}{" (related)" if e["vertical"] == prof["vertical"] else ""}</span>'
                        for e in extra), unsafe_allow_html=True)
            else:
                prior = st.multiselect("Earlier pages on this site (same-topic pages listed first)",
                                       sorted([p for p in SITE_PAGES if p != art.get("id")],
                                              key=lambda p: SITE_PAGES[p]["vertical"] != prof["vertical"]),
                                       format_func=lambda p: f"{SITE_PAGES[p]['title']}  ({SITE_PAGES[p]['vertical']})")

        with right:
            head("RESULT")
            res, auc = serve(prof, src, topic, prior, extra)
            st.session_state["last"] = (res, auc, art["url"])
            result_block(res, auc)
            with st.expander("All bids for this impression (intent buyers bid more as the score rises)"):
                if auc["bids"]:
                    st.dataframe(pd.DataFrame([{"Advertiser": b["advertiser"], "Deal": b["deal"], "Base bid (Rs)": b.get("base_bid", b["bid_cpm"]),
                                                "Bid for this score (Rs)": b["bid_cpm"]}
                                               for b in auc["bids"]]), hide_index=True, width="stretch")
                else:
                    st.write("No eligible bids.")
                if auc["floor"]:
                    st.caption(f"Publisher floor for scores of 80+: Rs {auc['floor']}")

# ---------- ADVERTISER ----------
with tab_biz:
    df = traffic()
    guide("Rahul buys ads for a mutual fund app. Without Intent Moments he pays for every Finance page view, even readers who are just browsing. "
          "With Intent Moments he sets a <b>minimum score</b> and only pays for readers above it. "
          "<b>Drag the slider:</b> a higher bar means fewer impressions, but a much higher click rate, so each click costs him less.")
    head("RAHUL SETS UP AN INTENT DEAL")
    c1, c2, c3 = st.columns(3)
    vert = c1.selectbox("Vertical", ["Finance", "Auto", "Travel"])
    min_score = c2.slider("Minimum Intent Moment Score", 0, 100, 71, step=1)
    cpm = c3.number_input("Bid CPM (Rs)", 40, 400, {"Finance": 125, "Auto": 112, "Travel": 100}[vert], step=5)

    v = df[df.vertical == vert]
    deal = v[(v.score >= min_score) & ((min_score < 71) | (v.confidence != "Low"))]
    flat = CATEGORY_CPM[vert]
    reach = len(deal) / max(len(v), 1)
    ctr_deal = deal.ctr.mean() if len(deal) else 0
    ctr_all = v.ctr.mean()
    cpc_deal = cpm / 1000 / ctr_deal if ctr_deal else 0
    cpc_all = flat / 1000 / ctr_all

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Share of page views you reach", f"{reach:.0%}")
    m2.metric("Expected CTR", f"{ctr_deal:.2%}", f"{(ctr_deal / ctr_all - 1) * 100:+.0f}% vs all {vert}" if ctr_deal else None)
    m3.metric("Cost per click", f"Rs {cpc_deal:.1f}" if cpc_deal else "n/a",
              f"{(cpc_deal / cpc_all - 1) * 100:+.0f}% vs without" if cpc_deal else None, delta_color="inverse")
    m4.metric(f"Cost per click without Intent Moments (all {vert})", f"Rs {cpc_all:.1f}", f"CPM Rs {flat}, CTR {ctr_all:.2%}", delta_color="off", delta_arrow="off")

    fig = go.Figure()
    for stage, colr in STAGE_COL.items():
        s = v[v.stage == stage]
        fig.add_histogram(x=s.score, xbins=dict(start=0, end=100, size=5), marker_color=colr, name=stage)
    fig.add_vline(x=min_score, line_color=PINK, line_dash="dash", annotation_text="your deal starts here")
    fig.update_layout(barmode="stack", height=320, margin=dict(l=10, r=10, t=30, b=10),
                      title=f"Simulated {vert} page views by Intent Moment Score", legend=dict(orientation="h"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.markdown('<div class="im-strip">Rahul pays a higher CPM, but only for readers who are ready, so each click costs less.</div>',
                unsafe_allow_html=True)
    st.caption("Simulated traffic of 8,000 page views. CTR assumptions by stage: Browsing 0.30%, Researching 0.85%, Ready to act 2.10%.")

# ---------- PUBLISHER ----------
with tab_biz:
    st.divider()
    df = traffic()
    guide("Priya runs a finance and travel site. <b>RPM</b> is what she earns per 1,000 page views. "
          "Here the same 8,000 simulated page views are priced two ways: without Intent Moments (one price per page tag) and with Intent Moments. "
          "Ready-to-act readers sell at a premium, so her overall earnings go up.")
    head("PRIYA'S DASHBOARD: RPM, WITH VS WITHOUT INTENT MOMENTS")
    rpm_s, rpm_f = df.scored_cpm.mean(), df.flat_cpm.mean()
    hi = df[df.stage == "Ready to act"]
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("RPM with Intent Moments (North Star)", f"Rs {rpm_s:.0f}", f"{(rpm_s / rpm_f - 1) * 100:+.1f}% vs without")
    p2.metric("RPM without Intent Moments", f"Rs {rpm_f:.0f}")
    p3.metric("CPM on Ready-to-act impressions", f"Rs {hi.scored_cpm.mean():.0f}",
              f"{(hi.scored_cpm.mean() / hi.flat_cpm.mean() - 1) * 100:+.0f}%")
    p4.metric("Fill rate", f"{(df.winner != 'Unfilled').mean():.0%}")

    by_stage = df.groupby("stage").agg(views=("score", "size"), scored=("scored_cpm", "mean"), flat=("flat_cpm", "mean")).reindex(
        ["Browsing", "Researching", "Ready to act"])
    fig = go.Figure()
    fig.add_bar(x=by_stage.index, y=by_stage.flat, name="Without Intent Moments", marker_color="#D9D6E0")
    fig.add_bar(x=by_stage.index, y=by_stage.scored, name="With Intent Moments", marker_color=PURPLE)
    fig.update_layout(barmode="group", height=300, title="Average CPM by intent stage (Rs)", margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h"), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    a, b = st.columns([1, 1.1], gap="large")
    a.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    with b:
        st.markdown("**RPM per article (Rs)**")
        per = df.groupby("article").agg(avg_score=("score", "mean"), today=("flat_cpm", "mean"), scored=("scored_cpm", "mean"))
        per["lift"] = (per.scored / per.today - 1) * 100
        per = per.sort_values("scored", ascending=False).round(0).reset_index()
        per["article"] = per["article"].str.split(":").str[0].str.slice(0, 38)
        per.columns = ["Article", "Avg score", "Without IM (Rs)", "With IM (Rs)", "Lift %"]
        st.dataframe(per, width="stretch", hide_index=True)
    st.markdown('<div class="im-strip">Priya\'s deep guides now earn more per view than her listicles. Quality content finally gets a premium.</div>',
                unsafe_allow_html=True)
    st.caption("Honest trade-off: browsing impressions sell slightly below the price without Intent Moments, because advertisers now pay for intent. "
               "High-intent pages more than make up for it.")

# ---------- UNDER THE HOOD ----------
with tab_hood:
    last = st.session_state.get("last")
    guide("For the technical reviewer. This tab proves two things: scoring adds only a few milliseconds to an ad request, "
          "and the engine never touches personal data. It reflects the last reader you ran in tab 1.")
    head("THE FLOW: ONE PAGE LOAD, TIMED")
    if last:
        res, auc, url = last
        t = {"Read the page": res["timings"]["Read the page"], "Read the arrival": res["timings"]["Read the arrival"],
             "Read the journey": res["timings"]["Read the journey"], "Score": res["timings"]["Score"], "Auction": auc["ms"]}
        fig = go.Figure(go.Bar(x=[v * 1000 for v in t.values()], y=list(t), orientation="h", marker_color=PURPLE,
                               text=[f"{v * 1000:.3f} ms" for v in t.values()], textposition="outside"))
        fig.update_layout(height=260, margin=dict(l=10, r=80, t=10, b=10), yaxis=dict(autorange="reversed"),
                          xaxis_title="milliseconds (measured on this server for your last request)",
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption(f"Total for the last request: {res['total_ms']:.2f} ms. Budget in production: under 20 ms. "
                   "Page profiles are built ahead of time, so the request path is only lookups and arithmetic.")

        c1, c2 = st.columns(2, gap="large")
        with c1:
            head("WHAT THE ENGINE SEES")
            st.json({
                "page_url": url,
                "referrer_type": res["referral"]["type"],
                "referrer_domain": res["referral"]["header"],
                "referrer_topic": res["referral"]["topic"],
                "pages_this_visit": len(res["session"]["pages"]),
                "related_pages_this_visit": res["session"]["related"],
            })
        with c2:
            head("WHAT IT NEVER SEES")
            for x in ["Third-party cookies or cross-site user IDs", "Name, email, phone or any personal data", "IP address or device fingerprint",
                      "Browsing on other websites", "Anything after the tab is closed (session data is cleared)"]:
                st.markdown(f"🚫 {x}")
    else:
        st.info("Run the live demo first, then come back to see your request timed.")

    head("THE RULES")
    st.markdown(
        "- **Score** = base from Page (weight 4) and Arrival (weight 3), plus a **journey bonus**: +6 for 1 related page earlier in "
        "this visit, +12 for 2, +15 for 3 or more. A first page, unrelated pages or a stripped referrer never count against the reader\n"
        "- **Arrival is scored by how they came, not by platform:** clicked an ad or cited by an AI assistant = high, search = medium-high, "
        "newsletter = medium, organic social scroll = low-medium. Read from the Referer header and URL tags. Starting values, set per vertical in the shadow test\n"
        "- **Stages:** 0 to 40 Browsing, 41 to 70 Researching, 71 to 100 Ready to act\n"
        "- **Confidence:** 3 signals High, 2 Medium, page only Low. Low confidence never gets Ready-to-act deals\n"
        "- **Auction:** first-price; advertisers bid on intent deals; for scores of 80+ the publisher floor is the page-tag CPM\n"
        "- **Search referrers** usually hide the query, so the referral score relies on the source type unless a topic is present")


# ---------- WHAT'S NEXT ----------
with tab_next:
    guide("The MVP reads three signals because they can ship in a quarter. The score is the platform: every new signal "
          "or feedback loop makes it sharper. The previews below are <b>coming soon</b> features, shown with illustrative numbers.",
          "FROM READING A MOMENT TO SELLING MOMENTS EVERYWHERE")
    PHASES = [
        ("LIVE IN THIS PROTOTYPE", "Phase 1: Read the moment", "Months 0 to 3",
         "Page, arrival and journey become one 0 to 100 score. Pilot with 5 to 10 publishers in Finance, Auto and Travel."),
        ("COMING SOON", "Phase 2: Read it better", "Months 3 to 6",
         "Add scroll depth, dwell time and tool use. AI reads long-tail pages. The score updates while the reader reads."),
        ("COMING SOON", "Phase 3: Learn what pays", "Months 6 to 12",
         "Advertisers share conversions in aggregate, with no user IDs. Weights learn per vertical which moments convert."),
        ("COMING SOON", "Phase 4: Sell moments everywhere", "Year 2",
         "The score travels in every bid request to every DSP, and extends to app, video and AI-answer traffic."),
    ]
    cols = st.columns(4, gap="small")
    for i, (col, (tag, h, when, b)) in enumerate(zip(cols, PHASES)):
        tag_col = PURPLE if i == 0 else PINK
        col.markdown(
            f'<div class="im-step" style="min-height:190px;{"border:2px solid " + PURPLE if i == 0 else ""}">'
            f'<div style="font-size:.68rem;letter-spacing:1.2px;font-weight:800;color:{tag_col}">{tag}</div>'
            f'<div class="h" style="margin-top:4px">{h}</div><div class="im-muted" style="font-size:.8rem">{when}</div>'
            f'<div class="b">{b}</div></div>', unsafe_allow_html=True)

    st.write("")
    head("PREVIEW, PHASE 2: THE SCORE RISES WHILE ARJUN READS")
    art = ARTICLES["fin_sip"]
    prof = profile_from_article(art)
    base, _ = serve(prof, "Instagram / Facebook post (organic scroll)", "", [])
    a, b = st.columns([1, 1.1], gap="large")
    with a:
        st.markdown(f"Arjun tapped a friend's Instagram post and landed on the SIP article. On arrival he scores **{base['score']}** ({base['stage']}). "
                    "Now watch what he does on the page.")
        scroll = st.slider("Scroll depth (%)", 0, 100, 20, step=10)
        dwell = st.slider("Time on page (seconds)", 0, 240, 30, step=15)
        tool = st.checkbox("Used the SIP returns calculator on the page")
        boost = round(min(scroll, 100) / 100 * 10 + min(dwell, 180) / 180 * 8 + (10 if tool else 0))
        live = min(100, base["score"] + boost)
        stage = stage_for(live)
        auc2 = run_auction(prof["vertical"], live, base["confidence"], topic=page_topic(prof))
        st.caption(f"In-page boost: scroll up to +10, time up to +8, tool use +10. Boost now: +{boost}.")
    with b:
        st.plotly_chart(gauge(live, stage, 200), width="stretch", config={"displayModeBar": False}, key="g_next")
        st.markdown(f'<div style="text-align:center;margin-top:-14px"><span class="im-stage" style="color:{STAGE_COL[stage]}">{stage}</span> '
                    f'<span class="im-muted">(was {base["score"]} on arrival)</span></div>', unsafe_allow_html=True)
        if auc2["winner"]:
            st.markdown(f'<div style="display:flex;justify-content:center;margin-top:10px">{ad_html(auc2["winner"])}</div>',
                        unsafe_allow_html=True)
            st.caption(f"Next ad slot on the page: {auc2['winner']['advertiser']} at Rs {auc2['winner']['bid_cpm']} CPM")
    st.markdown('<div class="im-strip">Phase 2 turns a Researching reader into a Ready-to-act one in the same visit, and the next ad slot knows it.</div>',
                unsafe_allow_html=True)

    st.write("")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        head("PREVIEW, PHASE 3: WEIGHTS THAT LEARN")
        st.markdown("The MVP uses fixed starting weights for every vertical. With conversion feedback, each vertical learns its own mix of page, arrival and journey.")
        W = pd.DataFrame({
            "Vertical": ["MVP (all)", "Finance", "Auto", "Travel"],
            "Page": [40, 35, 30, 45], "Arrival": [30, 25, 25, 35], "Journey": [30, 40, 45, 20],
        })
        fig = go.Figure()
        for sig, colr in [("Page", PURPLE), ("Arrival", "#B79BF0"), ("Journey", PINK)]:
            fig.add_bar(y=W.Vertical, x=W[sig], name=sig, orientation="h", marker_color=colr,
                        text=W[sig].astype(str) + "%", textposition="inside")
        fig.update_layout(barmode="stack", height=260, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h"),
                          xaxis=dict(visible=False), yaxis=dict(autorange="reversed"),
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption("Illustrative: Finance and Auto buyers research across many pages, so the journey matters more. "
                   "Travel bookings follow inspiration, so the page and arrival matter more.")
    with c2:
        head("PREVIEW, PHASE 4: THE SCORE IN EVERY BID REQUEST")
        st.markdown("The score becomes a standard field that any DSP can bid on, not only Media.net's own demand.")
        st.code("""{
  "id": "req-8f2c",
  "site": {"page": "moneydaily.in/investing/best-sip-plans-2027",
           "cat": ["IAB13"]},
  "imp": [{"banner": {"w": 300, "h": 250}}],
  "ext": {
    "intent_moment": {
      "score": 87,
      "stage": "ready_to_act",
      "confidence": "high",
      "signals": ["page", "arrival", "journey"]
    }
  }
}""", language="json")
        st.caption("No user ID, third-party cookie or IP inside the signal: only the moment.")

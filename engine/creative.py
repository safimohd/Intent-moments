"""Display ad creatives (300x250) for the fictional advertisers, rendered as HTML."""
from html import escape as esc

STYLE = {
    "fundwise":   ("#047857", "#10B981", "#FFFFFF", "Start SIP"),
    "loanlite":   ("#1E40AF", "#3B82F6", "#FFFFFF", "Check my offer"),
    "fundcompare":("#065F46", "#14B8A6", "#FFFFFF", "Compare funds"),
    "moneybasics":("#1E3A8A", "#38BDF8", "#FFFFFF", "Read the guide"),
    "rateradar":  ("#312E81", "#6366F1", "#FFFFFF", "Compare rates"),
    "drivetest":  ("#1F2937", "#475569", "#FB923C", "Book test drive"),
    "carloan":    ("#0F766E", "#2DD4BF", "#FFFFFF", "Check eligibility"),
    "autoins":    ("#3730A3", "#6366F1", "#FFFFFF", "Get my quote"),
    "goahotels":  ("#0E7490", "#22D3EE", "#FFFFFF", "See stays"),
    "tripcompare":("#172554", "#1D4ED8", "#FACC15", "Compare trips"),
    "luggage":    ("#BE123C", "#FB7185", "#FFFFFF", "Shop the sale"),
    "trustbank":  ("#134E4A", "#0D9488", "#FFFFFF", "Open account"),
    "catprep":    ("#7C2D12", "#EA580C", "#FFFFFF", "Enroll now"),
    "mbacompass": ("#312E81", "#7C3AED", "#FDE68A", "Compare schools"),
    "learnsphere":("#155E75", "#0EA5E9", "#FFFFFF", "Start free"),
    "pixelphone": ("#0F172A", "#334155", "#38BDF8", "Pre-order"),
    "gadgetguru": ("#4C1D95", "#A855F7", "#FFFFFF", "Compare now"),
    "cloudbox":   ("#1E3A8A", "#60A5FA", "#FFFFFF", "Get 100 GB"),
    "carefirst":  ("#065F46", "#34D399", "#FFFFFF", "Get a quote"),
    "labnow":     ("#9D174D", "#F472B6", "#FFFFFF", "Book a test"),
    "fitfuel":    ("#3F6212", "#84CC16", "#FFFFFF", "Shop now"),
    "skyhomes":   ("#1C1917", "#57534E", "#FBBF24", "Book a visit"),
    "homeloanx":  ("#1E40AF", "#06B6D4", "#FFFFFF", "Check eligibility"),
    "rentnest":   ("#9A3412", "#FB923C", "#FFFFFF", "Find a flat"),
    "hirefast":   ("#0C4A6E", "#0284C7", "#FFFFFF", "See roles"),
    "resumeai":   ("#581C87", "#C084FC", "#FFFFFF", "Build resume"),
    "skillup":    ("#14532D", "#22C55E", "#FFFFFF", "Join a cohort"),
    "dinedash":   ("#991B1B", "#F97316", "#FFFFFF", "Order now"),
    "chefbox":    ("#365314", "#A3E635", "#1A2E05", "Try a box"),
    "spicecraft": ("#78350F", "#D97706", "#FFFFFF", "Shop spices"),
    "streamflix": ("#18181B", "#B91C1C", "#FFFFFF", "Watch free"),
}


def initials(name):
    caps = [ch for ch in name if ch.isupper()]
    if len(caps) >= 2:
        return "".join(caps[:2])
    parts = [p for p in name.replace("-", " ").split() if p]
    return (parts[0][0] + (parts[1][0] if len(parts) > 1 else parts[0][1])).upper()


def ad_html(ad, width=300, height=250):
    c1, c2, accent, cta = STYLE.get(ad["id"], ("#4C1D95", "#7C3AED", "#FFFFFF", "Learn more"))
    return f"""
<div style="width:{width}px;height:{height}px;border-radius:6px;overflow:hidden;position:relative;
            background:linear-gradient(135deg,{c1} 0%,{c2} 100%);color:white;font-family:Inter,Segoe UI,Arial,sans-serif;
            box-shadow:0 1px 3px rgba(0,0,0,.15);">
  <div style="position:absolute;right:-40px;top:-40px;width:150px;height:150px;border-radius:50%;background:rgba(255,255,255,.10)"></div>
  <div style="position:absolute;right:30px;bottom:-60px;width:120px;height:120px;border-radius:50%;background:rgba(255,255,255,.07)"></div>
  <div style="position:absolute;right:6px;top:4px;font-size:9px;opacity:.85;background:rgba(0,0,0,.25);padding:1px 5px;border-radius:3px">Ad &#9432;</div>
  <div style="padding:16px 18px;position:relative">
    <div style="display:flex;align-items:center;gap:8px">
      <div style="width:30px;height:30px;border-radius:8px;background:white;color:{c1};font-weight:900;font-size:13px;
                  display:flex;align-items:center;justify-content:center">{esc(initials(ad['advertiser']))}</div>
      <div style="font-weight:800;font-size:15px;letter-spacing:.2px">{esc(ad['advertiser'])}</div>
    </div>
    <div style="font-weight:900;font-size:23px;line-height:1.15;margin-top:22px;color:{accent if accent != '#FFFFFF' else 'white'}">{esc(ad['headline'])}</div>
    <div style="font-size:13px;opacity:.92;margin-top:8px">{esc(ad['line'])}</div>
    <div style="position:absolute;left:18px;top:{height - 52}px;background:{accent};color:{c1};font-weight:800;font-size:13px;
                padding:8px 16px;border-radius:999px">{esc(cta)} &rsaquo;</div>
  </div>
</div>"""

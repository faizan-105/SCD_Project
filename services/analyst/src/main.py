"""M7 niche analyst: summarize evidence cards into transparent niche and time signals."""
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="M7 Niche and Trend Analyst", version="1.0.0")
STOP = {"with", "from", "that", "this", "into", "your", "their", "have", "will", "using", "platform", "startup", "software", "tool"}


class Card(BaseModel):
    card_id: str = Field(min_length=1, max_length=100)
    name: str = Field(max_length=300)
    summary: str = Field(max_length=1000)
    niche: str = Field(default="general", max_length=200)
    source: str = Field(max_length=50)
    published_at: date | None = None


class AnalyzeRequest(BaseModel):
    cards: list[Card] = Field(max_length=500)
    focus: str = Field(default="", max_length=200)


def trend_summary(month_counts: Counter, as_of: date) -> dict:
    current_month = as_of.year * 12 + as_of.month - 1
    latest_completed = current_month - 1

    def month_label(month_index: int) -> str:
        year, month_zero_based = divmod(month_index, 12)
        return f"{year:04d}-{month_zero_based + 1:02d}"

    recent_months = range(latest_completed - 2, latest_completed + 1)
    baseline_months = range(latest_completed - 5, latest_completed - 2)
    recent_count = sum(month_counts.get(month_label(month), 0) for month in recent_months)
    baseline_count = sum(month_counts.get(month_label(month), 0) for month in baseline_months)
    base = {"recent_3_month_cards": recent_count, "previous_3_month_cards": baseline_count,
            "window": "six completed calendar months", "growth_threshold_percent": 25,
            "minimum_window_cards": 6, "minimum_previous_3_month_cards": 2,
            "saturation_threshold_cards": 20,
            "basis": "dated card counts only; descriptive heuristic"}
    if recent_count + baseline_count < 6 or baseline_count < 2:
        return {**base, "status": "insufficient_data", "growth_percent": None}
    growth = (recent_count - baseline_count) / baseline_count * 100
    if growth >= 25 and recent_count >= 3:
        status = "rising"
    elif growth <= -25 and baseline_count >= 3:
        status = "declining"
    elif recent_count >= 20:
        status = "saturated_proxy"
    else:
        status = "flat"
    return {**base, "status": status, "growth_percent": round(growth, 1)}


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready"}


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    if not req.cards:
        return {"count": 0, "clusters": [], "trends": [], "gaps": [], "limitations": ["No evidence cards supplied"]}
    clusters = defaultdict(list)
    months = Counter()
    niche_months = defaultdict(Counter)
    terms = Counter()
    for card in req.cards:
        label = card.niche.strip().lower() if card.niche.strip() and card.niche.lower() != "general" else "unclassified"
        clusters[label].append(card)
        if card.published_at:
            month = card.published_at.strftime("%Y-%m")
            months[month] += 1
            niche_months[label][month] += 1
        terms.update(w for w in re.findall(r"[a-z0-9]{3,}", f"{card.name} {card.summary}".lower()) if w not in STOP)
    as_of = datetime.now(timezone.utc).date()
    summaries = [{"niche": name, "cards": len(rows), "sources": sorted({c.source for c in rows}),
                  "examples": [{"card_id": c.card_id, "name": c.name} for c in rows[:3]],
                  "trend": trend_summary(niche_months[name], as_of)}
                 for name, rows in sorted(clusters.items(), key=lambda p: (-len(p[1]), p[0]))]
    dated = sorted(months.items())
    trends = [{"month": month, "cards": count} for month, count in dated]
    top_terms = [{"term": term, "count": count} for term, count in terms.most_common(20)]
    seen = {c.niche.lower() for c in req.cards if c.niche and c.niche.lower() != "general"}
    gaps = [{"gap": f"Investigate unmet needs around {item['term']}", "signal": item["count"],
             "basis": "term frequency in supplied evidence", "evidence_ids": [c.card_id for c in req.cards if item["term"] in (c.name + " " + c.summary).lower()][:5]}
            for item in top_terms[:5]]
    return {"count": len(req.cards), "focus": req.focus, "clusters": summaries,
            "trends": trends, "top_terms": top_terms, "gaps": gaps,
            "known_niches": sorted(seen), "limitations": ["Niche labels and term counts are descriptive heuristics, not validated market-size estimates.",
            "Trend counts use six completed months of dated cards; collection coverage can bias comparisons.",
            "saturated_proxy means high recent card volume with limited short-term growth; it is not proof of market saturation."]}

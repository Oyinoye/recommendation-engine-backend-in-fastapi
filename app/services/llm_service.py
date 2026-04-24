import json
from datetime import datetime

from vertexai import init as vertex_init
from vertexai.generative_models import GenerativeModel

from ..backoff import is_vertex_retryable, with_exponential_backoff
from ..config import get_settings
from ..logger import logger
from ..models import DbEventRow, UserContextRecord


def summarize_events(events: list[DbEventRow]) -> tuple[str, str, str]:
    counts: dict[str, int] = {}
    for event in events:
        counts[event.event_type] = counts.get(event.event_type, 0) + 1
    breakdown = "\n".join(f"- {event_type}: {count}" for event_type, count in counts.items())
    first = events[-1] if events else None
    last = events[0] if events else None
    days = 0.0
    if first and last:
        days = (last.timestamp - first.timestamp).total_seconds() / (60 * 60 * 24)
    recent = "\n".join(f"[{event.event_type}] {event.timestamp.isoformat()}" for event in events[:10])
    return breakdown, recent, f"{days:.1f}"


def build_prompt(events: list[DbEventRow]) -> str:
    breakdown, recent, days = summarize_events(events)
    return f"""You are an expert marketing analyst. Analyze user behavior and return ONLY valid JSON (no markdown).

USER EVENTS (most recent first): {len(events)} events, span ~{days} days.

BREAKDOWN:
{breakdown}

RECENT:
{recent}

Return JSON with keys:
persona (string), segment (one of: High Value|At Risk|Casual|New User|Loyal),
confidence_score (0-1), top_interests (string array max 5), engagement_score (0-10),
churn_risk (Low|Medium|High), recommendations (string array max 5), behavioral_traits (object)."""


def normalize_context(parsed: dict) -> UserContextRecord:
    churn_risk = parsed.get("churn_risk")
    if churn_risk not in {"Low", "Medium", "High"}:
        churn_risk = "Medium"
    return UserContextRecord(
        persona=parsed.get("persona") or "Unclassified user",
        segment=parsed.get("segment") or "Casual",
        confidence_score=max(0.0, min(1.0, float(parsed.get("confidence_score", 0.5)))),
        top_interests=list(parsed.get("top_interests") or ["General"])[:5],
        engagement_score=max(0.0, min(10.0, float(parsed.get("engagement_score", 5)))),
        churn_risk=churn_risk,
        recommendations=list(parsed.get("recommendations") or [])[:5],
        behavioral_traits=parsed.get("behavioral_traits") or {},
        generated_at=datetime.utcnow().isoformat(),
    )


def fallback_context_from_heuristics(events: list[DbEventRow]) -> UserContextRecord:
    purchases = [event for event in events if event.event_type == "purchase"]
    total_spent = sum(float((event.properties or {}).get("amount", 0) or 0) for event in purchases)
    segment = "Casual"
    if len(purchases) > 10:
        segment = "High Value"
    elif len(purchases) > 2:
        segment = "Loyal"
    return UserContextRecord(
        persona=f"{segment} shopper",
        segment=segment,
        confidence_score=0.35,
        top_interests=["Shopping", "Browsing"],
        engagement_score=min(10.0, len(events) / 5),
        churn_risk="High" if not purchases else "Low",
        recommendations=["Complete profile", "Explore recommendations"],
        behavioral_traits={"purchase_count": len(purchases), "total_spent": total_spent},
        generated_at=datetime.utcnow().isoformat(),
    )


async def generate_user_context_from_events(events: list[DbEventRow]) -> UserContextRecord:
    settings = get_settings()
    if settings.USE_MOCK_VERTEX:
        return fallback_context_from_heuristics(events)

    vertex_init(project=settings.GCP_PROJECT_ID, location=settings.VERTEX_LOCATION)
    model = GenerativeModel(settings.VERTEX_MODEL)
    prompt = build_prompt(events)

    async def _generate():
        response = await model.generate_content_async(prompt)
        text = getattr(response, "text", "") or ""
        if not text:
            raise RuntimeError("Empty model response")
        return text

    text = await with_exponential_backoff(_generate, max_retries=5, is_retryable=is_vertex_retryable)
    try:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("No JSON object in model output")
        parsed = json.loads(text[start : end + 1])
        return normalize_context(parsed)
    except Exception as exc:  # pragma: no cover - depends on external service format
        logger.warning("Failed to parse LLM JSON; using heuristic fallback error=%s", exc)
        return fallback_context_from_heuristics(events)

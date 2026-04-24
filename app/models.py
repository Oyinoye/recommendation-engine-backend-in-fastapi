from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


EventType = Literal["page_view", "button_click", "purchase", "signup", "login"]


class IngestEventBody(BaseModel):
    event_id: Optional[UUID] = None
    user_id: str = Field(min_length=1, max_length=255)
    event_type: EventType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    properties: dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = Field(default=None, max_length=255)


class BatchBody(BaseModel):
    events: list[IngestEventBody] = Field(min_length=1, max_length=1000)


class RealtimeEvent(BaseModel):
    id: str
    tenant_id: str
    user_id: str
    event_type: str
    timestamp: str
    properties: dict[str, Any] = Field(default_factory=dict)


class DbEventRow(BaseModel):
    event_id: str
    event_type: str
    timestamp: datetime
    properties: dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None


class UserContextRecord(BaseModel):
    persona: str
    segment: str
    confidence_score: float
    top_interests: list[str]
    engagement_score: float
    churn_risk: str
    recommendations: list[str]
    behavioral_traits: dict[str, Any] = Field(default_factory=dict)
    generated_at: str

    model_config = ConfigDict(extra="allow")

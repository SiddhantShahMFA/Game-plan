from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class ValidationError(ValueError):
    """Raised when an event payload does not match the normalized contract."""


class Decision(StrEnum):
    AUTO_DRAFT = "auto_draft"
    MANUAL_REVIEW = "manual_review"
    IGNORE = "ignore"


class EventClass(StrEnum):
    GOAL = "goal"
    MILESTONE = "milestone"
    SENSITIVE = "sensitive_event"


@dataclass(frozen=True, slots=True)
class NormalizedEvent:
    match_id: str
    event_id: str
    event_type: str
    timestamp: str
    team: str
    score_state: str
    player: str | None = None
    context_tags: list[str] | None = None
    competition: str | None = None
    minute: int | None = None

    @classmethod
    def from_raw(cls, raw_event: dict[str, Any]) -> "NormalizedEvent":
        required_fields = ["match_id", "event_id", "event_type", "timestamp", "team", "score_state"]
        missing = [field for field in required_fields if not raw_event.get(field)]
        if missing:
            missing_list = ", ".join(sorted(missing))
            raise ValidationError(f"Missing required fields: {missing_list}")

        context_tags = raw_event.get("context_tags", [])
        if context_tags is None:
            context_tags = []
        if not isinstance(context_tags, list):
            raise ValidationError("context_tags must be a list when provided")

        timestamp = str(raw_event["timestamp"])
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValidationError("timestamp must be a valid ISO-8601 string") from exc

        minute = raw_event.get("minute")
        if minute in ("", None):
            normalized_minute = None
        else:
            try:
                normalized_minute = int(minute)
            except (TypeError, ValueError) as exc:
                raise ValidationError("minute must be an integer when provided") from exc

        return cls(
            match_id=str(raw_event["match_id"]),
            event_id=str(raw_event["event_id"]),
            event_type=str(raw_event["event_type"]),
            timestamp=timestamp,
            team=str(raw_event["team"]),
            score_state=str(raw_event["score_state"]),
            player=str(raw_event["player"]) if raw_event.get("player") else None,
            context_tags=[str(tag) for tag in context_tags],
            competition=str(raw_event["competition"]) if raw_event.get("competition") else None,
            minute=normalized_minute,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Classification:
    event_class: EventClass | None
    decision: Decision
    rationale: str


@dataclass(frozen=True, slots=True)
class DraftPackage:
    event_class: EventClass
    decision: Decision
    x_draft: str
    instagram_story: dict[str, str]
    asset_reference: str
    rationale: str


@dataclass(frozen=True, slots=True)
class ProcessResult:
    status: str
    rationale: str
    latency_ms: int
    event_id: str | None = None
    event_class: EventClass | None = None
    decision: Decision | None = None
    draft_package: DraftPackage | None = None
    approval_id: int | None = None
    approval_status: str | None = None
    violations: list[str] | None = None

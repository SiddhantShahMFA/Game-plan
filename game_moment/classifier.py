from __future__ import annotations

from game_moment.models import Classification, Decision, EventClass, NormalizedEvent

SENSITIVE_TYPES = {"red_card", "injury", "controversy"}
MILESTONE_TYPES = {"player_milestone", "team_milestone", "milestone"}


def classify_event(event: NormalizedEvent) -> Classification:
    raw_type = event.event_type.lower()
    tags = {tag.lower() for tag in event.context_tags or []}

    if raw_type == "goal":
        return Classification(
            event_class=EventClass.GOAL,
            decision=Decision.AUTO_DRAFT,
            rationale="Goal detected from the replay feed.",
        )

    if raw_type in MILESTONE_TYPES or any("milestone" in tag or "appearance" in tag for tag in tags):
        return Classification(
            event_class=EventClass.MILESTONE,
            decision=Decision.AUTO_DRAFT,
            rationale="Milestone event detected from match context.",
        )

    if raw_type in SENSITIVE_TYPES:
        return Classification(
            event_class=EventClass.SENSITIVE,
            decision=Decision.MANUAL_REVIEW,
            rationale="Sensitive event requires manual review before any export.",
        )

    return Classification(
        event_class=None,
        decision=Decision.IGNORE,
        rationale="Event type is outside the v1 football POC scope.",
    )

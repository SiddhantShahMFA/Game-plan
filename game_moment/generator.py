from __future__ import annotations

from game_moment.config import TeamProfile
from game_moment.models import Classification, DraftPackage, EventClass, NormalizedEvent


def generate_draft(
    event: NormalizedEvent,
    classification: Classification,
    team_profile: TeamProfile,
) -> DraftPackage:
    if classification.event_class is None:
        raise ValueError("Cannot generate a draft for an ignored event.")

    event_class = classification.event_class
    if event_class is EventClass.GOAL:
        x_draft = _goal_x_copy(event, team_profile)
        instagram_story = {
            "headline": "GOAL",
            "subhead": f"{event.team} lead {event.score_state}",
            "cta": "Approve for instant match-day post",
        }
    elif event_class is EventClass.MILESTONE:
        x_draft = _milestone_x_copy(event, team_profile)
        instagram_story = {
            "headline": "MILESTONE",
            "subhead": _milestone_story_subhead(event),
            "cta": "Review the club milestone update",
        }
    else:
        x_draft = _sensitive_x_copy(event, team_profile)
        instagram_story = {
            "headline": "MATCH UPDATE",
            "subhead": _sensitive_story_subhead(event),
            "cta": "Manual review required",
        }

    asset_reference = team_profile.asset_templates[event_class.value]
    return DraftPackage(
        event_class=event_class,
        decision=classification.decision,
        x_draft=x_draft,
        instagram_story=instagram_story,
        asset_reference=asset_reference,
        rationale=classification.rationale,
    )


def _goal_x_copy(event: NormalizedEvent, team_profile: TeamProfile) -> str:
    actor = event.player or f"{event.team}"
    minute_text = f" in the {event.minute}th minute" if event.minute is not None else ""
    context_text = _goal_context(event)
    return (
        f"Goal for {event.team}. {actor} makes it {event.score_state}{minute_text}. "
        f"{context_text} {team_profile.social_hashtag}"
    ).strip()


def _milestone_x_copy(event: NormalizedEvent, team_profile: TeamProfile) -> str:
    actor = event.player or event.team
    milestone_label = _humanize_context(event.context_tags)
    return (
        f"Milestone moment for {event.team}. {actor} marks {milestone_label}. "
        f"Scoreline: {event.score_state}. {team_profile.social_hashtag}"
    )


def _sensitive_x_copy(event: NormalizedEvent, team_profile: TeamProfile) -> str:
    subject = event.player or event.team
    event_label = event.event_type.replace("_", " ")
    return (
        f"Match update for {event.team}. {subject} is involved in a {event_label}. "
        f"Review required before any post is exported. {team_profile.social_hashtag}"
    )


def _goal_context(event: NormalizedEvent) -> str:
    tags = {tag.lower() for tag in event.context_tags or []}
    if "lead_change" in tags:
        return "The lead has changed and the crowd is on its feet."
    if "late_goal" in tags:
        return "A late swing has shifted the momentum."
    return "The attack is rewarded with a quick match update."


def _milestone_story_subhead(event: NormalizedEvent) -> str:
    actor = event.player or event.team
    return f"{actor} reaches {_humanize_context(event.context_tags)}"


def _sensitive_story_subhead(event: NormalizedEvent) -> str:
    return f"{event.event_type.replace('_', ' ').title()} under review"


def _humanize_context(context_tags: list[str] | None) -> str:
    if not context_tags:
        return "a club milestone"
    primary_tag = context_tags[0].replace("_", " ")
    return primary_tag

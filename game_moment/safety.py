from __future__ import annotations

from dataclasses import replace

from game_moment.models import Decision, DraftPackage


def apply_brand_safety(
    draft_package: DraftPackage,
    banned_phrases: list[str],
) -> tuple[DraftPackage, list[str]]:
    violations: list[str] = []
    x_draft = _redact_phrases(draft_package.x_draft, banned_phrases, violations)
    instagram_story = {
        key: _redact_phrases(value, banned_phrases, violations)
        for key, value in draft_package.instagram_story.items()
    }

    updated_decision = draft_package.decision
    updated_rationale = draft_package.rationale
    if violations and updated_decision is Decision.AUTO_DRAFT:
        updated_decision = Decision.MANUAL_REVIEW
        updated_rationale = f"{draft_package.rationale} Brand-safety review required."

    updated_package = replace(
        draft_package,
        decision=updated_decision,
        x_draft=x_draft,
        instagram_story=instagram_story,
        rationale=updated_rationale,
    )
    return updated_package, sorted(set(violations))


def _redact_phrases(text: str, banned_phrases: list[str], violations: list[str]) -> str:
    sanitized = text
    for phrase in banned_phrases:
        if phrase in sanitized.lower():
            violations.append(phrase)
            sanitized = _replace_case_insensitive(sanitized, phrase, "[redacted]")
    return sanitized


def _replace_case_insensitive(text: str, phrase: str, replacement: str) -> str:
    lower_text = text.lower()
    lower_phrase = phrase.lower()
    start = 0
    parts: list[str] = []

    while True:
        index = lower_text.find(lower_phrase, start)
        if index == -1:
            parts.append(text[start:])
            break
        parts.append(text[start:index])
        parts.append(replacement)
        start = index + len(phrase)

    return "".join(parts)

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class TeamProfile:
    team_name: str
    voice: str
    social_hashtag: str
    reviewer_name: str
    banned_phrases: list[str]
    asset_templates: dict[str, str]


def load_team_profile(path: Path) -> TeamProfile:
    payload = json.loads(path.read_text())
    return TeamProfile(
        team_name=payload["team_name"],
        voice=payload["voice"],
        social_hashtag=payload["social_hashtag"],
        reviewer_name=payload["reviewer_name"],
        banned_phrases=[phrase.lower() for phrase in payload["banned_phrases"]],
        asset_templates=payload["asset_templates"],
    )

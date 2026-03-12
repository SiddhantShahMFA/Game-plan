from __future__ import annotations

from pathlib import Path

from game_moment.config import load_team_profile
from game_moment.models import Decision, DraftPackage, EventClass
from game_moment.safety import apply_brand_safety
from game_moment.service import GameMomentService
from game_moment.storage import Storage

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def test_brand_safety_redacts_banned_phrases() -> None:
    package = DraftPackage(
        event_class=EventClass.GOAL,
        decision=Decision.AUTO_DRAFT,
        x_draft="Home FC crushed the visitors tonight.",
        instagram_story={"headline": "GOAL", "subhead": "A crushed defence", "cta": "Approve"},
        asset_reference="story_template_goal_v1",
        rationale="Goal detected from the replay feed.",
    )

    safe_package, violations = apply_brand_safety(package, ["crushed"])

    assert safe_package.decision is Decision.MANUAL_REVIEW
    assert "[redacted]" in safe_package.x_draft
    assert violations == ["crushed"]


def test_approval_and_export_are_persisted(tmp_path: Path) -> None:
    storage = Storage(tmp_path / "test.db")
    storage.initialize()
    service = GameMomentService(storage=storage, team_profile=load_team_profile(DATA_DIR / "team_profile.json"))

    result = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_export",
            "event_type": "goal",
            "timestamp": "2026-03-12T18:22:00Z",
            "team": "Home FC",
            "player": "Alex Forward",
            "score_state": "1-0",
            "context_tags": ["lead_change"],
        }
    )

    service.approve(result.approval_id)
    payload = service.export(result.approval_id)

    assert payload["event_id"] == "evt_export"
    assert storage.get_metrics()["approved"] == 1
    exports = storage.list_exports(limit=5)
    assert len(exports) == 1

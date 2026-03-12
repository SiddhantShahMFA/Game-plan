from __future__ import annotations

from pathlib import Path

from game_moment.config import load_team_profile
from game_moment.models import Decision, NormalizedEvent, ValidationError
from game_moment.service import GameMomentService
from game_moment.storage import Storage

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def build_service(tmp_path: Path) -> GameMomentService:
    storage = Storage(tmp_path / "test.db")
    storage.initialize()
    return GameMomentService(storage=storage, team_profile=load_team_profile(DATA_DIR / "team_profile.json"))


def test_normalized_event_requires_required_fields() -> None:
    try:
        NormalizedEvent.from_raw({"event_id": "evt_1"})
    except ValidationError as exc:
        assert "match_id" in str(exc)
    else:
        raise AssertionError("ValidationError was not raised for missing required fields")


def test_duplicate_events_are_ignored(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    raw_event = {
        "match_id": "match_001",
        "event_id": "evt_1001",
        "event_type": "goal",
        "timestamp": "2026-03-12T18:22:00Z",
        "team": "Home FC",
        "player": "Alex Forward",
        "score_state": "1-0",
        "context_tags": ["lead_change"],
    }
    first = service.process_raw_event(raw_event)
    second = service.process_raw_event(raw_event)
    assert first.status == "generated"
    assert second.status == "duplicate"


def test_goal_and_sensitive_events_generate_expected_decisions(tmp_path: Path) -> None:
    service = build_service(tmp_path)

    goal = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_goal",
            "event_type": "goal",
            "timestamp": "2026-03-12T18:22:00Z",
            "team": "Home FC",
            "player": "Alex Forward",
            "score_state": "1-0",
            "minute": 22,
            "context_tags": ["lead_change"],
        }
    )
    sensitive = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_red",
            "event_type": "red_card",
            "timestamp": "2026-03-12T19:01:00Z",
            "team": "Away United",
            "player": "Morgan Defender",
            "score_state": "1-0",
            "minute": 61,
            "context_tags": ["disciplinary"],
        }
    )

    assert goal.decision is Decision.AUTO_DRAFT
    assert sensitive.decision is Decision.MANUAL_REVIEW
    assert sensitive.approval_status == "pending_manual_review"


def test_generator_uses_fallback_copy_when_player_is_missing(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    result = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_milestone",
            "event_type": "player_milestone",
            "timestamp": "2026-03-12T18:39:00Z",
            "team": "Home FC",
            "score_state": "1-0",
            "context_tags": ["100th_appearance", "milestone"],
        }
    )
    assert result.status == "generated"
    assert "Home FC" in result.draft_package.x_draft


def test_malformed_event_is_logged_without_breaking_flow(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    malformed = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_bad",
            "event_type": "goal",
            "timestamp": "2026-03-12T18:22:00Z",
            "score_state": "1-0",
        }
    )
    good = service.process_raw_event(
        {
            "match_id": "match_001",
            "event_id": "evt_good",
            "event_type": "goal",
            "timestamp": "2026-03-12T18:24:00Z",
            "team": "Home FC",
            "player": "Alex Forward",
            "score_state": "1-0",
        }
    )
    assert malformed.status == "malformed"
    assert good.status == "generated"

from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter

from game_moment.classifier import classify_event
from game_moment.config import TeamProfile
from game_moment.generator import generate_draft
from game_moment.models import Decision, NormalizedEvent, ProcessResult, ValidationError
from game_moment.safety import apply_brand_safety
from game_moment.storage import Storage


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class GameMomentService:
    def __init__(self, storage: Storage, team_profile: TeamProfile) -> None:
        self.storage = storage
        self.team_profile = team_profile

    def process_raw_event(self, raw_event: dict) -> ProcessResult:
        start = perf_counter()
        processed_at = utc_now()

        try:
            event = NormalizedEvent.from_raw(raw_event)
        except ValidationError as exc:
            self.storage.record_malformed_event(raw_event=raw_event, reason=str(exc), processed_at=processed_at)
            return ProcessResult(
                status="malformed",
                rationale=str(exc),
                latency_ms=_latency_ms(start),
                event_id=raw_event.get("event_id"),
            )

        if self.storage.event_exists(event.event_id):
            return ProcessResult(
                status="duplicate",
                rationale="Duplicate event ignored by event_id deduplication.",
                latency_ms=_latency_ms(start),
                event_id=event.event_id,
            )

        classification = classify_event(event)
        ingest_status = "ignored" if classification.decision is Decision.IGNORE else "accepted"
        ingested_event_id = self.storage.record_ingested_event(
            event=event,
            ingest_status=ingest_status,
            reason=classification.rationale,
            raw_event=raw_event,
            processed_at=processed_at,
        )

        if classification.decision is Decision.IGNORE:
            return ProcessResult(
                status="ignored",
                rationale=classification.rationale,
                latency_ms=_latency_ms(start),
                event_id=event.event_id,
            )

        draft_package = generate_draft(event, classification, self.team_profile)
        safe_package, violations = apply_brand_safety(draft_package, self.team_profile.banned_phrases)
        approval_status = "pending_manual_review" if safe_package.decision is Decision.MANUAL_REVIEW else "pending_review"
        draft_id = self.storage.record_draft(
            ingested_event_id=ingested_event_id,
            draft_package=safe_package,
            violations=violations,
            created_at=processed_at,
        )
        approval_id = self.storage.record_approval(
            draft_id=draft_id,
            status=approval_status,
            rationale=safe_package.rationale,
            audit_timestamp=processed_at,
        )
        return ProcessResult(
            status="generated",
            rationale=safe_package.rationale,
            latency_ms=_latency_ms(start),
            event_id=event.event_id,
            event_class=safe_package.event_class,
            decision=safe_package.decision,
            draft_package=safe_package,
            approval_id=approval_id,
            approval_status=approval_status,
            violations=violations,
        )

    def approve(self, approval_id: int) -> None:
        self.storage.update_approval(
            approval_id=approval_id,
            status="approved",
            reviewer=self.team_profile.reviewer_name,
            rationale="Approved in the Streamlit review queue.",
            reviewed_at=utc_now(),
        )

    def reject(self, approval_id: int) -> None:
        self.storage.update_approval(
            approval_id=approval_id,
            status="rejected",
            reviewer=self.team_profile.reviewer_name,
            rationale="Rejected in the Streamlit review queue.",
            reviewed_at=utc_now(),
        )

    def export(self, approval_id: int) -> dict:
        export_ready = self.storage.get_export_payload(approval_id)
        payload = {
            "match_id": export_ready["match_id"],
            "event_id": export_ready["event_id"],
            "decision": export_ready["decision"],
            "x_draft": export_ready["x_draft"],
            "instagram_story": export_ready["instagram_story"],
            "asset_reference": export_ready["asset_reference"],
            "exported_at": utc_now(),
        }
        self.storage.record_export(approval_id=approval_id, payload=payload, exported_at=payload["exported_at"])
        return payload

    def reset_demo(self) -> None:
        self.storage.reset()


def _latency_ms(start: float) -> int:
    return int((perf_counter() - start) * 1000)

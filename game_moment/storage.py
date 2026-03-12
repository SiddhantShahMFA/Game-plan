from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from game_moment.models import DraftPackage, NormalizedEvent

SCHEMA = """
CREATE TABLE IF NOT EXISTS ingested_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id TEXT,
    event_id TEXT UNIQUE,
    raw_event_type TEXT NOT NULL,
    event_timestamp TEXT,
    team TEXT,
    player TEXT,
    score_state TEXT,
    context_tags_json TEXT NOT NULL,
    ingest_status TEXT NOT NULL,
    reason TEXT NOT NULL,
    raw_payload_json TEXT NOT NULL,
    processed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS generated_drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ingested_event_id INTEGER NOT NULL UNIQUE,
    event_class TEXT NOT NULL,
    decision TEXT NOT NULL,
    x_draft TEXT NOT NULL,
    instagram_story_json TEXT NOT NULL,
    asset_reference TEXT NOT NULL,
    rationale TEXT NOT NULL,
    violations_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(ingested_event_id) REFERENCES ingested_events(id)
);

CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_id INTEGER NOT NULL UNIQUE,
    status TEXT NOT NULL,
    rationale TEXT NOT NULL,
    reviewer TEXT,
    reviewed_at TEXT,
    audit_timestamp TEXT NOT NULL,
    FOREIGN KEY(draft_id) REFERENCES generated_drafts(id)
);

CREATE TABLE IF NOT EXISTS exports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    approval_id INTEGER NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    exported_at TEXT NOT NULL,
    FOREIGN KEY(approval_id) REFERENCES approvals(id)
);
"""


class Storage:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(SCHEMA)

    def reset(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM exports")
            connection.execute("DELETE FROM approvals")
            connection.execute("DELETE FROM generated_drafts")
            connection.execute("DELETE FROM ingested_events")

    def event_exists(self, event_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM ingested_events WHERE event_id = ? LIMIT 1",
                (event_id,),
            ).fetchone()
        return row is not None

    def record_ingested_event(
        self,
        event: NormalizedEvent,
        ingest_status: str,
        reason: str,
        raw_event: dict[str, Any],
        processed_at: str,
    ) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO ingested_events (
                    match_id, event_id, raw_event_type, event_timestamp, team, player,
                    score_state, context_tags_json, ingest_status, reason, raw_payload_json, processed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.match_id,
                    event.event_id,
                    event.event_type,
                    event.timestamp,
                    event.team,
                    event.player,
                    event.score_state,
                    json.dumps(event.context_tags or []),
                    ingest_status,
                    reason,
                    json.dumps(raw_event),
                    processed_at,
                ),
            )
            return int(cursor.lastrowid)

    def record_malformed_event(self, raw_event: dict[str, Any], reason: str, processed_at: str) -> int:
        event_id = raw_event.get("event_id")
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO ingested_events (
                    match_id, event_id, raw_event_type, event_timestamp, team, player,
                    score_state, context_tags_json, ingest_status, reason, raw_payload_json, processed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    raw_event.get("match_id"),
                    event_id,
                    raw_event.get("event_type", "unknown"),
                    raw_event.get("timestamp"),
                    raw_event.get("team"),
                    raw_event.get("player"),
                    raw_event.get("score_state"),
                    json.dumps(raw_event.get("context_tags", [])),
                    "malformed",
                    reason,
                    json.dumps(raw_event),
                    processed_at,
                ),
            )
            return int(cursor.lastrowid)

    def record_draft(
        self,
        ingested_event_id: int,
        draft_package: DraftPackage,
        violations: list[str],
        created_at: str,
    ) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO generated_drafts (
                    ingested_event_id, event_class, decision, x_draft, instagram_story_json,
                    asset_reference, rationale, violations_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ingested_event_id,
                    draft_package.event_class.value,
                    draft_package.decision.value,
                    draft_package.x_draft,
                    json.dumps(draft_package.instagram_story),
                    draft_package.asset_reference,
                    draft_package.rationale,
                    json.dumps(violations),
                    created_at,
                ),
            )
            return int(cursor.lastrowid)

    def record_approval(self, draft_id: int, status: str, rationale: str, audit_timestamp: str) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO approvals (draft_id, status, rationale, audit_timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (draft_id, status, rationale, audit_timestamp),
            )
            return int(cursor.lastrowid)

    def update_approval(
        self,
        approval_id: int,
        status: str,
        reviewer: str,
        rationale: str,
        reviewed_at: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE approvals
                SET status = ?, reviewer = ?, rationale = ?, reviewed_at = ?
                WHERE id = ?
                """,
                (status, reviewer, rationale, reviewed_at, approval_id),
            )

    def record_export(self, approval_id: int, payload: dict[str, Any], exported_at: str) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO exports (approval_id, payload_json, exported_at)
                VALUES (?, ?, ?)
                """,
                (approval_id, json.dumps(payload), exported_at),
            )
            return int(cursor.lastrowid)

    def list_pending_approvals(self) -> list[dict[str, Any]]:
        query = """
        SELECT
            approvals.id AS approval_id,
            approvals.status AS approval_status,
            approvals.rationale AS approval_rationale,
            generated_drafts.event_class,
            generated_drafts.decision,
            generated_drafts.x_draft,
            generated_drafts.instagram_story_json,
            generated_drafts.asset_reference,
            generated_drafts.violations_json,
            ingested_events.event_id,
            ingested_events.match_id,
            ingested_events.team,
            ingested_events.player,
            ingested_events.score_state
        FROM approvals
        JOIN generated_drafts ON generated_drafts.id = approvals.draft_id
        JOIN ingested_events ON ingested_events.id = generated_drafts.ingested_event_id
        WHERE approvals.status IN ('pending_review', 'pending_manual_review')
        ORDER BY approvals.audit_timestamp ASC
        """
        with self._connect() as connection:
            rows = connection.execute(query).fetchall()
        return [self._approval_row_to_dict(row) for row in rows]

    def list_export_ready(self) -> list[dict[str, Any]]:
        query = """
        SELECT
            approvals.id AS approval_id,
            generated_drafts.id AS draft_id,
            generated_drafts.event_class,
            generated_drafts.decision,
            generated_drafts.x_draft,
            generated_drafts.instagram_story_json,
            generated_drafts.asset_reference,
            ingested_events.event_id,
            ingested_events.match_id
        FROM approvals
        JOIN generated_drafts ON generated_drafts.id = approvals.draft_id
        JOIN ingested_events ON ingested_events.id = generated_drafts.ingested_event_id
        LEFT JOIN exports ON exports.approval_id = approvals.id
        WHERE approvals.status = 'approved' AND exports.id IS NULL
        ORDER BY approvals.reviewed_at ASC
        """
        with self._connect() as connection:
            rows = connection.execute(query).fetchall()
        return [self._export_ready_row_to_dict(row) for row in rows]

    def get_export_payload(self, approval_id: int) -> dict[str, Any]:
        query = """
        SELECT
            approvals.id AS approval_id,
            generated_drafts.decision,
            generated_drafts.x_draft,
            generated_drafts.instagram_story_json,
            generated_drafts.asset_reference,
            ingested_events.event_id,
            ingested_events.match_id
        FROM approvals
        JOIN generated_drafts ON generated_drafts.id = approvals.draft_id
        JOIN ingested_events ON ingested_events.id = generated_drafts.ingested_event_id
        LEFT JOIN exports ON exports.approval_id = approvals.id
        WHERE approvals.id = ? AND approvals.status = 'approved' AND exports.id IS NULL
        """
        with self._connect() as connection:
            row = connection.execute(query, (approval_id,)).fetchone()
        if row is None:
            raise ValueError("Approval is not ready for export.")
        return self._export_ready_row_to_dict(row)

    def list_recent_history(self, limit: int = 20) -> list[dict[str, Any]]:
        query = """
        SELECT
            ingested_events.event_id,
            ingested_events.raw_event_type,
            ingested_events.team,
            ingested_events.ingest_status,
            COALESCE(approvals.status, 'not_applicable') AS approval_status,
            COALESCE(exports.exported_at, '-') AS exported_at,
            ingested_events.processed_at
        FROM ingested_events
        LEFT JOIN generated_drafts ON generated_drafts.ingested_event_id = ingested_events.id
        LEFT JOIN approvals ON approvals.draft_id = generated_drafts.id
        LEFT JOIN exports ON exports.approval_id = approvals.id
        ORDER BY ingested_events.id DESC
        LIMIT ?
        """
        with self._connect() as connection:
            rows = connection.execute(query, (limit,)).fetchall()
        return [dict(row) for row in rows]

    def list_exports(self, limit: int = 10) -> list[dict[str, Any]]:
        query = """
        SELECT
            exports.id AS export_id,
            ingested_events.event_id,
            exports.payload_json
        FROM exports
        JOIN approvals ON approvals.id = exports.approval_id
        JOIN generated_drafts ON generated_drafts.id = approvals.draft_id
        JOIN ingested_events ON ingested_events.id = generated_drafts.ingested_event_id
        ORDER BY exports.id DESC
        LIMIT ?
        """
        with self._connect() as connection:
            rows = connection.execute(query, (limit,)).fetchall()
        return [
            {
                "export_id": row["export_id"],
                "event_id": row["event_id"],
                "payload": json.loads(row["payload_json"]),
            }
            for row in rows
        ]

    def get_metrics(self) -> dict[str, int]:
        query = """
        SELECT
            (SELECT COUNT(*) FROM generated_drafts) AS drafts,
            (SELECT COUNT(*) FROM approvals WHERE status IN ('pending_review', 'pending_manual_review')) AS pending,
            (SELECT COUNT(*) FROM approvals WHERE status = 'approved') AS approved,
            (SELECT COUNT(*) FROM exports) AS exports
        """
        with self._connect() as connection:
            row = connection.execute(query).fetchone()
        return dict(row)

    def _approval_row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "approval_id": row["approval_id"],
            "approval_status": row["approval_status"],
            "approval_rationale": row["approval_rationale"],
            "event_class": row["event_class"],
            "decision": row["decision"],
            "x_draft": row["x_draft"],
            "instagram_story": json.loads(row["instagram_story_json"]),
            "asset_reference": row["asset_reference"],
            "violations": json.loads(row["violations_json"]),
            "event_id": row["event_id"],
            "match_id": row["match_id"],
            "team": row["team"],
            "player": row["player"],
            "score_state": row["score_state"],
        }

    def _export_ready_row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "approval_id": row["approval_id"],
            "draft_id": row["draft_id"] if "draft_id" in row.keys() else None,
            "event_class": row["event_class"] if "event_class" in row.keys() else None,
            "decision": row["decision"],
            "x_draft": row["x_draft"],
            "instagram_story": json.loads(row["instagram_story_json"]),
            "asset_reference": row["asset_reference"],
            "event_id": row["event_id"],
            "match_id": row["match_id"],
        }

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

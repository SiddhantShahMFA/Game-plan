from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class ReplayFeed:
    match_id: str
    events: list[dict[str, Any]]

    @classmethod
    def from_path(cls, path: Path) -> "ReplayFeed":
        payload = json.loads(path.read_text())
        events = sorted(payload["events"], key=lambda event: event["timestamp"])
        return cls(match_id=payload["match_id"], events=events)

    @property
    def total_events(self) -> int:
        return len(self.events)

    def event_at(self, index: int) -> dict[str, Any] | None:
        if index < 0 or index >= self.total_events:
            return None
        return self.events[index]

    def preview(self, start_index: int, count: int = 3) -> list[dict[str, Any]]:
        return self.events[start_index : start_index + count]

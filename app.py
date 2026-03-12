from __future__ import annotations

import time
from pathlib import Path

import streamlit as st

from game_moment.config import load_team_profile
from game_moment.replay import ReplayFeed
from game_moment.service import GameMomentService
from game_moment.storage import Storage

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
RUNTIME_DIR = ROOT / "runtime"
DB_PATH = RUNTIME_DIR / "game_moment.db"
PROFILE_PATH = DATA_DIR / "team_profile.json"
REPLAY_PATH = DATA_DIR / "sample_match.json"


@st.cache_resource
def get_service() -> GameMomentService:
    RUNTIME_DIR.mkdir(exist_ok=True)
    storage = Storage(DB_PATH)
    storage.initialize()
    profile = load_team_profile(PROFILE_PATH)
    return GameMomentService(storage=storage, team_profile=profile)


@st.cache_resource
def get_replay_feed() -> ReplayFeed:
    return ReplayFeed.from_path(REPLAY_PATH)


def initialize_state() -> None:
    state = st.session_state
    state.setdefault("replay_index", 0)
    state.setdefault("playing", False)
    state.setdefault("replay_speed", 1.5)
    state.setdefault("current_result", None)
    state.setdefault("recent_results", [])


def reset_demo(service: GameMomentService) -> None:
    service.reset_demo()
    st.session_state.replay_index = 0
    st.session_state.playing = False
    st.session_state.current_result = None
    st.session_state.recent_results = []


def process_next_event(service: GameMomentService, replay_feed: ReplayFeed) -> bool:
    index = st.session_state.replay_index
    event = replay_feed.event_at(index)
    if event is None:
        st.session_state.playing = False
        return False

    result = service.process_raw_event(event)
    st.session_state.current_result = result
    st.session_state.replay_index = index + 1
    st.session_state.recent_results = [result, *st.session_state.recent_results[:9]]
    return True


def render_result_card() -> None:
    result = st.session_state.current_result
    if result is None:
        st.info("Start the replay or step through the sample match to generate the first draft.")
        return

    label_map = {
        "generated": "Draft generated",
        "ignored": "Ignored",
        "duplicate": "Duplicate",
        "malformed": "Malformed",
    }
    status_label = label_map.get(result.status, result.status.title())
    st.subheader("Latest event")
    st.write(f"**Status:** {status_label}")
    st.write(f"**Rationale:** {result.rationale}")
    st.write(f"**Latency:** {result.latency_ms} ms")
    if result.event_id:
        st.write(f"**Event ID:** `{result.event_id}`")
    if result.event_class:
        st.write(f"**Event Class:** `{result.event_class.value}`")
    if result.decision:
        st.write(f"**Decision:** `{result.decision.value}`")
    if result.draft_package:
        st.code(result.draft_package.x_draft)
        st.json(result.draft_package.instagram_story)
        if result.violations:
            st.warning(f"Brand-safety redactions: {', '.join(result.violations)}")


def render_approval_queue(service: GameMomentService) -> None:
    st.subheader("Approval queue")
    queue_items = service.storage.list_pending_approvals()
    if not queue_items:
        st.caption("No drafts awaiting review.")
        return

    for item in queue_items:
        with st.container(border=True):
            st.write(
                f"**{item['team']}** · `{item['event_class']}` · "
                f"`{item['approval_status']}` · Event `{item['event_id']}`"
            )
            st.write(item["approval_rationale"])
            st.code(item["x_draft"])
            st.json(item["instagram_story"])
            st.caption(f"Asset reference: {item['asset_reference']}")
            columns = st.columns(2)
            with columns[0]:
                if st.button("Approve", key=f"approve-{item['approval_id']}"):
                    service.approve(item["approval_id"])
                    st.rerun()
            with columns[1]:
                if st.button("Reject", key=f"reject-{item['approval_id']}"):
                    service.reject(item["approval_id"])
                    st.rerun()


def render_export_area(service: GameMomentService) -> None:
    st.subheader("Approved drafts")
    export_ready = service.storage.list_export_ready()
    if not export_ready:
        st.caption("No approved drafts ready for export.")
    for item in export_ready:
        with st.container(border=True):
            st.write(f"**Event `{item['event_id']}`** · `{item['event_class']}`")
            st.code(item["x_draft"])
            if st.button("Export payload", key=f"export-{item['approval_id']}"):
                payload = service.export(item["approval_id"])
                st.success("Draft exported.")
                st.json(payload)
                st.rerun()

    st.subheader("History")
    recent = service.storage.list_recent_history(limit=20)
    if recent:
        st.dataframe(recent, use_container_width=True)
    else:
        st.caption("History will appear once the replay starts.")

    exports = service.storage.list_exports(limit=10)
    if exports:
        st.subheader("Exports")
        for export in exports:
            with st.expander(f"Export {export['export_id']} · Event {export['event_id']}"):
                st.json(export["payload"])


def main() -> None:
    st.set_page_config(page_title="Game Moment POC", layout="wide")
    initialize_state()
    service = get_service()
    replay_feed = get_replay_feed()

    st.title("Game Moment POC")
    st.caption(
        "Football-only demo: replay one sample match, generate brand-safe drafts, and "
        "approve or export them faster than a manual social workflow."
    )

    metrics = service.storage.get_metrics()
    top_metrics = st.columns(5)
    top_metrics[0].metric("Replay progress", f"{st.session_state.replay_index}/{replay_feed.total_events}")
    top_metrics[1].metric("Drafts", metrics["drafts"])
    top_metrics[2].metric("Pending", metrics["pending"])
    top_metrics[3].metric("Approved", metrics["approved"])
    top_metrics[4].metric("Exports", metrics["exports"])

    controls = st.columns([1, 1, 1, 1, 2])
    if controls[0].button("Start replay", use_container_width=True):
        st.session_state.playing = True
    if controls[1].button("Pause", use_container_width=True):
        st.session_state.playing = False
    step_clicked = controls[2].button("Step", use_container_width=True)
    if controls[3].button("Reset", use_container_width=True):
        reset_demo(service)
        st.rerun()
    speed = controls[4].slider(
        "Replay speed (seconds per event)",
        min_value=0.5,
        max_value=5.0,
        value=float(st.session_state.replay_speed),
        step=0.5,
    )
    st.session_state.replay_speed = speed

    processed_this_run = False
    if step_clicked and not st.session_state.playing:
        processed_this_run = process_next_event(service, replay_feed)

    if st.session_state.playing and not processed_this_run:
        processed_this_run = process_next_event(service, replay_feed)

    left, right = st.columns([1, 1])
    with left:
        render_result_card()
        st.subheader("Upcoming events")
        st.json(replay_feed.preview(st.session_state.replay_index, count=3))
    with right:
        render_approval_queue(service)

    render_export_area(service)

    if st.session_state.playing and st.session_state.replay_index < replay_feed.total_events:
        time.sleep(st.session_state.replay_speed)
        st.rerun()
    if st.session_state.playing and st.session_state.replay_index >= replay_feed.total_events:
        st.session_state.playing = False
        st.info("Replay complete.")


if __name__ == "__main__":
    main()

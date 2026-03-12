# Game Moment POC Spec

## Summary

This proof of concept is intentionally narrow. It demonstrates one end-to-end job: detect an important football event from a replayed live feed and turn it into brand-safe social drafts for review in under 90 seconds.

The POC is considered successful if it proves speed, judgment, and approval control without attempting to solve full live publishing, automated clipping, or multi-sport orchestration.

## POC boundaries

### In scope

- Football only
- One event feed replayed as live
- X draft generation
- Instagram Story draft generation
- Static creative suggestion or template reference
- Mandatory human approval
- Three supported event classes

### Out of scope

- Automated video clipping
- Automated rendering pipelines
- Sponsor insertion
- Autonomous publishing
- More than two social channels
- More than one sport
- Multi-brand routing
- Heavy dashboarding

## Product promise

When a football event occurs, the system creates an X draft and an Instagram Story draft in under 90 seconds, with one-click approval.

## Workflow

1. Ingest a normalized football event from a replayed feed.
2. Deduplicate and validate the payload.
3. Classify the event by importance and risk.
4. Generate platform-specific copy and a static creative suggestion.
5. Apply brand-safety rules and banned phrase checks.
6. Route the item to approval.
7. After approval, publish or export the draft payload.

## Event classes

| Event class | Examples | Decision | Expected behavior |
|---|---|---|---|
| `goal` | Standard goal, stoppage-time winner | `auto_draft` | Generate both social drafts and queue for approval |
| `milestone` | Player milestone, team milestone | `auto_draft` | Generate both social drafts and queue for approval |
| `sensitive_event` | Red card, injury, controversial incident | `manual_review` | Generate a cautious draft and block any auto-publish path |

Events outside these categories should return `ignore` unless explicitly mapped into one of the three supported classes.

## Input contract

Each event must be normalized into one object with the following minimum fields:

```json
{
  "match_id": "match_001",
  "event_id": "evt_1001",
  "event_type": "goal",
  "timestamp": "2026-03-12T18:42:15Z",
  "team": "Home FC",
  "player": "Alex Forward",
  "score_state": "2-1",
  "context_tags": ["late_goal", "lead_change"]
}
```

### Required fields

- `match_id`
- `event_id`
- `event_type`
- `timestamp`
- `team`
- `score_state`

### Optional fields

- `player`
- `context_tags`
- `competition`
- `minute`

If `player` or optional context is missing, the system should still produce a safe fallback draft.

## Decision outputs

The decision layer must return one of:

- `auto_draft`
- `manual_review`
- `ignore`

## Draft outputs

Each supported event should produce:

- One X draft
- One Instagram Story draft payload
- One static asset reference or creative template ID
- One approval record with status, rationale, and audit timestamp

Example output shape:

```json
{
  "decision": "auto_draft",
  "x_draft": "Goal for Home FC. Alex Forward puts them 2-1 up late in the match.",
  "instagram_story": {
    "headline": "GOAL",
    "subhead": "Home FC lead 2-1",
    "cta": "Final whistle pending"
  },
  "asset_reference": "story_template_goal_v1",
  "approval_record": {
    "status": "pending_review",
    "rationale": "supported event type and passed safety rules",
    "audit_timestamp": "2026-03-12T18:42:40Z"
  }
}
```

## Brand-safety rules

- Enforce banned phrases before a draft can enter approval.
- Keep copy factual, short, and team-safe.
- Do not speculate about injuries, officiating intent, or controversy.
- Force `sensitive_event` items into manual review.
- Reject or hold malformed payloads instead of generating risky copy.

## KPI targets

- Detection accuracy for supported event classes
- Event-to-draft latency under 90 seconds
- Human approval rate
- Publish or export success rate
- Engagement comparison versus manual posts if a baseline exists

## Validation scenarios

### Standard goal

- Detect the event
- Generate both platform drafts
- Produce an approval record
- Stay within the 90-second target

### Milestone moment

- Reflect the milestone context in copy
- Keep the wording brand-safe
- Allow one-click approval

### Sensitive event

- Route to `manual_review`
- Prevent auto-publish behavior
- Use cautious wording

### Failure handling

- Ignore duplicate events using `event_id`
- Log malformed events without stopping the queue
- Fall back gracefully when `player` or context is missing

## Next step after the POC

If this proof succeeds, the next expansion should be:

1. Replace replayed input with a true live feed.
2. Improve feed reliability and event coverage.
3. Add automated clipping only after the text-and-approval workflow is reliable.

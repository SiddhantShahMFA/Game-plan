# Game-plan

Game-plan defines a narrow proof of concept for `Game Moment`, an AI-assisted sports marketing workflow that turns important live football events into brand-safe social drafts faster than a human team.

## POC focus

- Sport: football only
- Data mode: one event feed replayed as live for the demo
- Platforms: X and Instagram Story
- Media: text plus static creative only
- Control: human approval required before publish or export

## Product promise

When a football event occurs, Game Moment creates an X draft and an Instagram Story draft in under 90 seconds, with one-click approval.

## Included event classes

- `goal`: generate drafts automatically
- `milestone`: generate drafts automatically
- `sensitive_event`: generate drafts but require manual review

## Workflow

1. Ingest a normalized football event.
2. Classify the event as auto-draft, manual-review, or ignore.
3. Generate platform-specific copy and a static creative suggestion.
4. Apply brand-safety and banned-phrase rules.
5. Send the output to an approval queue before publish or export.

## Out of scope for v1

- Automated video clipping or rendering
- Sponsor automation
- Autonomous publishing
- Multi-sport support
- Multi-brand voice support
- Analytics beyond basic POC KPIs

## Documentation

- [Game Moment POC spec](docs/game_moment_poc.md)
- [Release log](docs/releases.md)

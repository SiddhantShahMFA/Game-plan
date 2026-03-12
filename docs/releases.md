# Release Log

Use one line per shipped change.

| Date | Branch | Commit | Type | Summary | AI Tool | AI Usage | Human Check | Validation | Client Impact | Rollback | Defect Found |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-03-12 | ai/game-moment-poc | pending | docs | Add a narrow Game Moment POC spec and README guidance | codex | docs | self-verified | manual; Snyk scan blocked because elevated permission was denied | Clarifies the v1 football-only POC scope and workflow | Revert the documentation changes | none |
| 2026-03-12 | feat/game-moment-streamlit-poc | pending | feat | Add the first runnable Streamlit Game Moment POC with replay, approval, and export flow | codex | code | self-verified | automated tests passed; Streamlit startup validated; Snyk scan blocked because elevated permission was denied | Adds a local football replay demo that generates brand-safe social drafts with approval and export state | Revert the app, sample data, and README changes | none |

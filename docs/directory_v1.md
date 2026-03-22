# Directory V1

This v1 layout optimizes for four things:

- strong runtime guardrails
- per-topic persistence
- per-run auditability
- future implementation without major reshuffling

## Top level

- `SKILL.md`: skill entrypoint and runtime contract.
- `manifests/`: metadata and tool policy.
- `prompts/`: modular behavior prompts grouped by workflow phase.
- `templates/`: canonical file shapes for new topics and new runs.
- `data/`: runtime state, split into global indexes and per-topic folders.
- `schemas/`: formal validation contracts for the most important JSON runtime files.
- `docs/`: architecture and design rationale.
- `scripts/`: future helpers for initialization, locking, sync, and report upload.
- `tests/`: future guardrail tests.

## Why run-centric logging

Daily files alone are not enough because one date can contain multiple runs, interruptions, or resumes. The v1 layout therefore stores run state in:

- `data/topics/<topic_id>/runs/<run_id>/`

This keeps events, active sources, token usage, notebook sync, and report generation bound to one execution window.

## Why topic-centric state

Long-lived state belongs to the topic, not the run:

- topic config
- notebook binding
- study plan
- source pool
- latest checkpoint

That is why those files live directly under `data/topics/<topic_id>/`.

# token_eater

`token_eater` is a controlled long-horizon learning skill that studies a user-approved topic under explicit budget and interruption rules, continuously accumulates knowledge in a single NotebookLM notebook per topic, and produces a top-down daily report the next morning.

## Design goals

- Strong authorization before any token-consuming run.
- Strong convergence with `shortlisted sources <= 50`.
- Strong persistence into one NotebookLM notebook per topic.
- Strong interruption support for `stop`, `pause`, and `terminate`.
- Run-level logging so progress, budget usage, and notebook updates are auditable.

## Repository layout

The repository is organized around five layers:

- `prompts/`: behavior and workflow prompts for setup, planning, execution, tools, and reporting.
- `templates/`: canonical file templates for request, config, study plan, run log, and daily report.
- `data/`: runtime storage layout, including global indexes and per-topic state.
- `docs/`: architecture, state machine, edge cases, and directory rationale.
- `scripts/` and `tests/`: future implementation helpers and guardrail tests.
- `schemas/`: formal JSON schemas for key runtime files.

See [docs/directory_v1.md](docs/directory_v1.md) for the detailed v1 structure and file responsibilities.
See [docs/schema_guide.md](docs/schema_guide.md) for what the schemas are enforcing and why.

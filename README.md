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

## MVP CLI

This repository now includes a runnable local CLI:

```bash
python3 scripts/token_eater.py --help
```

You can also install it as a command:

```bash
pip install -e .
token-eater --help
```

Typical flow:

```bash
python3 scripts/token_eater.py init-topic \
  --topic "NotebookLM evaluation" \
  --trigger-mode manual \
  --budget-mode coding_plan \
  --model gpt-5.4 \
  --token-cap 10000 \
  --language-focus english \
  --content-types web,pdf \
  --notebook-mode reuse_existing \
  --notebook-url "https://notebooklm.google.com/notebook/..."

python3 scripts/token_eater.py add-source \
  --topic-id notebooklm-evaluation \
  --title "NotebookLM guide" \
  --url "https://example.com/guide" \
  --source-type web \
  --reason "high signal overview" \
  --priority 90 \
  --shortlist

python3 scripts/token_eater.py start-run \
  --topic-id notebooklm-evaluation \
  --remaining-budget-before 9000 \
  --confirm
```

Useful management commands:

```bash
python3 scripts/token_eater.py status --topic-id notebooklm-evaluation
python3 scripts/token_eater.py validate-all
python3 scripts/token_eater.py configure-tools \
  --topic-id notebooklm-evaluation \
  --create-notebook-command 'printf "{\"notebook_id\":\"nb-demo\",\"notebook_url\":\"https://notebooklm.google.com/notebook/demo\"}\n"' \
  --token-budget-command 'printf "9000\n"'
python3 scripts/token_eater.py provision-notebook --topic-id notebooklm-evaluation --execute
```

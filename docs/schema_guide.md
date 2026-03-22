# Schema Guide

## What "formal schema" means

A formal schema is a machine-checkable contract for a file.

Instead of saying:

- `config.json` should contain model, token cap, and schedule

the schema says:

- which fields are required
- each field's type
- which values are allowed
- which combinations are valid
- which limits must never be exceeded

That turns a loose convention into something tools can validate automatically.

## Why this matters for `token_eater`

`token_eater` has hard guardrails:

- no unauthorized model usage
- no silent model switching
- `shortlisted sources <= 50`
- one topic bound to one notebook
- scheduled runs must respect preauthorization
- squeeze mode should trigger near budget exhaustion

If these rules live only in prompts, they can drift over time. Schemas make the most important runtime files enforce those rules at the data layer too.

## What is covered in v1

The current schema set covers:

- [topic_config.schema.json](../schemas/topic_config.schema.json)
- [notebook_binding.schema.json](../schemas/notebook_binding.schema.json)
- [shortlisted_sources.schema.json](../schemas/shortlisted_sources.schema.json)
- [active_run.schema.json](../schemas/active_run.schema.json)
- [run_event.schema.json](../schemas/run_event.schema.json)
- [token_usage.schema.json](../schemas/token_usage.schema.json)

## What "tightening" means in practice

Here are concrete examples of tightening:

- `budget_mode` can only be `coding_plan` or `api`
- `coding_plan` token cap cannot exceed `10000`
- `draft` topics may keep placeholders, but non-draft topics must provide real budget and scope values
- scheduled topics must have a real `HH:MM` time and a non-empty timezone
- manual topics cannot pretend schedule is enabled
- `shortlisted.json` cannot hold more than `50` sources
- `reuse_existing` notebook mode must provide a notebook id or notebook url
- an `idle` active run lock must not contain a run id

## One important note

Schema validation is strongest when paired with scripts or tests that actually run validation before writes. The schemas added here define the contract first; later we can add validators in `scripts/` or `tests/` to enforce them automatically.

Also note that JSON Schema is best at static shape and allowed-value checks. Arithmetic relationships such as `remaining_before - consumed = remaining_after` are better enforced in code or tests.

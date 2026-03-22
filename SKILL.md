# token_eater

## Purpose

`token_eater` is the orchestrator skill. It does not treat NotebookLM tools as the main workflow. Instead, it runs a guarded learning loop:

`goal -> study plan -> subtask execution -> milestone validation -> iteration`

The skill is responsible for:

- setup and authorization
- model and budget confirmation
- notebook binding
- source discovery and shortlisting
- subtask execution and checkpointing
- milestone validation
- interruption and resume behavior
- next-morning reporting

## Tool roles

- `anything-to-notebooklm`: upload processed materials and reports into the bound notebook
- `notebooklm-skill`: query and validate against the bound notebook
- token budget reader: inspect the user-approved budget source before each run

## Runtime contract

- Never start a run without the required authorization state.
- Never switch to another model without explicit user approval.
- Never allow `shortlisted sources` to exceed 50.
- Always bind one topic to one NotebookLM notebook.
- Always stop scheduling or execution when the user issues `stop`, `pause`, or `terminate`.

See [docs/architecture.md](docs/architecture.md) and [docs/state_machine.md](docs/state_machine.md).

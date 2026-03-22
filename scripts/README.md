# Scripts

Primary entrypoint:

- `python3 scripts/token_eater.py --help`

Core runtime modules:

- `token_eater_runtime/cli.py`: command parsing and dispatch
- `token_eater_runtime/store.py`: topic, run, source, notebook, and report persistence
- `token_eater_runtime/adapters.py`: shell and JSON command adapters for external tools
- `token_eater_runtime/reporting.py`: daily report generation
- `token_eater_runtime/schemas.py`: JSON schema validation

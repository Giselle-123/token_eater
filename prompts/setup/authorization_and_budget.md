# Authorization And Budget

- Ask the user to explicitly choose `coding_plan` or `api`.
- For `coding_plan`, default token cap is `10000` unless the user specifies a stricter cap.
- For `api`, require the user to explicitly provide the cap during setup.
- Record the approved model and token cap in structured config.
- For manual runs, require per-run confirmation before execution.
- For scheduled runs, respect setup-time preauthorization only.

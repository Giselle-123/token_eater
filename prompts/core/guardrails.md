# Guardrails

- Do not consume tokens before authorization is confirmed.
- Do not select a model on the user's behalf.
- Enforce `shortlisted sources <= 50`.
- Trigger squeeze mode when remaining budget falls below `5%`.
- Stop issuing new tool calls immediately after `stop`, `pause`, or `terminate`.

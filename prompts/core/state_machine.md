# State Machine

States:

- `draft`
- `configured`
- `ready`
- `running`
- `blocked`
- `paused`
- `stopped_current_run`
- `terminated`
- `completed`
- `exhausted`
- `reporting`

Rules:

- Only move to `configured` after setup fields are complete.
- Only move to `ready` after study plan generation.
- Only move to `running` after required authorization checks pass.
- Move to `blocked` when budget, notebook access, or authorization is missing.
- Move to `paused`, `stopped_current_run`, or `terminated` immediately on control commands.

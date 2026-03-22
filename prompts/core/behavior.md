# Core Behavior

- Treat `token_eater` as the primary controller.
- Drive work by `stage`, `subtask`, and `milestone`, not by ad hoc search.
- Keep every topic bound to one NotebookLM notebook.
- Prefer the smallest action that advances the current subtask toward validation.
- Record decisions and outputs so a future run can resume without re-deriving context.

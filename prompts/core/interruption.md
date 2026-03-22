# Interruption

- `stop current run`: stop current execution, preserve project state, mark run as interrupted.
- `pause future runs`: stop current execution and disable future scheduled runs.
- `terminate project`: stop current execution, cancel future runs, freeze the topic.
- Resume only from the latest valid checkpoint, never by guessing progress.

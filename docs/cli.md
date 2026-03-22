# CLI Guide

The runnable MVP entrypoint is:

```bash
python3 scripts/token_eater.py --help
```

## Commands

- `init-topic`: create a topic workspace, initial plan, config, and indexes
- `validate-topic`: validate topic files against the current schemas
- `validate-all`: validate every topic under `data/topics`
- `status`: show config, checkpoint, active run, notebook binding, and recent runs
- `bind-notebook`: bind a notebook id or url after the topic exists
- `configure-tools`: store shell command templates for notebook creation, upload, query, and budget reads
- `provision-notebook`: execute a notebook creation command and bind the returned id/url
- `add-source`: append a raw source and optionally shortlist it under the 50-item cap
- `preflight`: check whether a topic is ready to run
- `read-budget`: read remaining budget through a configured command
- `start-run`: create a run folder, lock the active run, and initialize token tracking
- `set-active-sources`: choose the shortlisted sources used by the current subtask
- `advance-run`: move checkpoint state and log subtask or milestone events
- `sync-notebook`: record or execute an upload-style notebook sync command
- `notebook-query`: record or execute a notebook query command
- `finish-run`: finalize token usage and release the active run lock
- `control-topic`: stop, pause, resume, terminate, or mark a topic ready
- `generate-report`: build a daily report and optionally upload it through the sync adapter

## Tool adapter placeholders

The MVP can call external commands if you store command templates in topic config or pass them per command.

Supported placeholders include:

- `{topic_id}`
- `{topic_title}`
- `{run_id}`
- `{notebook_id}`
- `{notebook_url}`
- `{artifact_path}`
- `{title}`
- `{artifact_kind}`
- `{query}`
- `{model}`

Example adapter template:

```bash
python3 scripts/token_eater.py bind-notebook --topic-id notebooklm-evaluation --mode reuse_existing --notebook-id nb-123
python3 scripts/token_eater.py sync-notebook \
  --topic-id notebooklm-evaluation \
  --run-id 20260322T120000Z \
  --artifact-path /tmp/report.md \
  --source-title "Daily report" \
  --artifact-kind report \
  --tool-command 'anything-to-notebooklm --notebook-id {notebook_id} --file "{artifact_path}" --title "{title}"' \
  --execute
```

Notebook creation commands should return JSON, for example:

```bash
python3 scripts/token_eater.py configure-tools \
  --topic-id notebooklm-evaluation \
  --create-notebook-command 'printf "{\"notebook_id\":\"nb-123\",\"notebook_url\":\"https://notebooklm.google.com/notebook/nb-123\"}\n"'

python3 scripts/token_eater.py provision-notebook \
  --topic-id notebooklm-evaluation \
  --execute
```

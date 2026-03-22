from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from .adapters import AdapterError, run_json_template, run_shell_template
from .constants import GLOBAL_ROOT, SOURCE_LIMIT, SQUEEZE_THRESHOLD_PERCENT, TOPICS_ROOT
from .planner import generate_study_plan
from .reporting import build_daily_report, load_notebook_updates
from .schemas import validate_data, validate_jsonl_file
from .utils import (
    append_jsonl,
    bool_text,
    ensure_dir,
    now_iso,
    parse_csv,
    read_json,
    read_jsonl,
    read_text,
    run_id_now,
    slugify,
    write_json,
    write_text,
)


class TokenEaterError(RuntimeError):
    pass


def ensure_runtime_layout() -> None:
    ensure_dir(GLOBAL_ROOT)
    ensure_dir(TOPICS_ROOT)
    _ensure_global_file(GLOBAL_ROOT / "topic_index.json", {"topics": []})
    _ensure_global_file(GLOBAL_ROOT / "schedule_index.json", {"schedules": []})
    _ensure_global_file(GLOBAL_ROOT / "model_budget_registry.json", {"models": []})


def topic_dir(topic_id: str) -> Path:
    return TOPICS_ROOT / topic_id


def topic_paths(topic_id: str) -> dict[str, Path]:
    root = topic_dir(topic_id)
    return {
        "root": root,
        "request": root / "request.md",
        "config": root / "config.json",
        "study_plan": root / "study_plan.md",
        "notebook_binding": root / "notebook_binding.json",
        "raw_results": root / "source_pool" / "raw_results.jsonl",
        "shortlisted": root / "source_pool" / "shortlisted.json",
        "replacement_log": root / "source_pool" / "replacement_log.jsonl",
        "latest_checkpoint": root / "checkpoints" / "latest.json",
        "milestone_status": root / "checkpoints" / "milestone_status.json",
        "active_run": root / "checkpoints" / "active_run.json",
        "reports_index": root / "reports" / "index.json",
        "runs": root / "runs",
    }


def run_paths(topic_id: str, run_id: str) -> dict[str, Path]:
    root = topic_dir(topic_id) / "runs" / run_id
    return {
        "root": root,
        "artifacts": root / "artifacts",
        "run_md": root / "run.md",
        "events": root / "events.jsonl",
        "active_sources": root / "active_sources.json",
        "token_usage": root / "token_usage.json",
        "notebook_sync": root / "notebook_sync.json",
        "report": root / "report.md",
    }


def init_topic(args: Any) -> dict[str, Any]:
    ensure_runtime_layout()
    topic_id = args.topic_id or slugify(args.topic)
    paths = topic_paths(topic_id)
    if paths["root"].exists():
        raise TokenEaterError(f"topic '{topic_id}' already exists")

    ensure_dir(paths["root"])
    ensure_dir(paths["root"] / "source_pool")
    ensure_dir(paths["root"] / "checkpoints")
    ensure_dir(paths["root"] / "runs")
    ensure_dir(paths["root"] / "reports")

    content_types = parse_csv(args.content_types)
    config = {
        "topic_id": topic_id,
        "topic_title": args.topic,
        "status": "ready",
        "trigger_mode": args.trigger_mode,
        "schedule": {
            "enabled": args.trigger_mode == "scheduled",
            "time": args.schedule_time or "",
            "timezone": args.timezone or "",
        },
        "authorization": {
            "budget_mode": args.budget_mode,
            "model": args.model,
            "token_cap": args.token_cap,
            "manual_requires_confirmation": True,
            "scheduled_is_preauthorized": args.trigger_mode == "scheduled",
        },
        "scope": {
            "language_focus": args.language_focus,
            "content_types": content_types,
        },
        "notebook": {
            "mode": args.notebook_mode,
            "notebook_id": args.notebook_id or "",
            "notebook_url": args.notebook_url or "",
        },
        "execution": {
            "wait_for_start_signal": args.wait_for_start_signal,
            "squeeze_threshold_percent": SQUEEZE_THRESHOLD_PERCENT,
        },
        "tooling": {
            "create_notebook_command": args.create_notebook_command or "",
            "anything_to_notebooklm_command": args.anything_to_notebooklm_command or "",
            "notebooklm_query_command": args.notebooklm_query_command or "",
            "token_budget_command": args.token_budget_command or "",
        },
    }
    request_md = render_request_md(config)
    binding = {
        "topic_id": topic_id,
        "binding_mode": args.notebook_mode,
        "notebook_id": args.notebook_id or "",
        "notebook_url": args.notebook_url or "",
        "created_at": now_iso(),
        "last_verified_at": "",
    }
    shortlisted = {"limit": SOURCE_LIMIT, "sources": []}
    active_run = {"run_id": "", "status": "idle"}
    latest_checkpoint = {"run_id": "", "stage_id": "", "subtask_id": "", "milestone_id": "", "resume_hint": ""}
    milestone_status = {"milestones": []}
    study_plan = generate_study_plan(args.topic, args.language_focus, content_types)

    write_text(paths["request"], request_md)
    write_json(paths["config"], config)
    write_text(paths["study_plan"], study_plan)
    write_json(paths["notebook_binding"], binding)
    write_text(paths["raw_results"], "")
    write_json(paths["shortlisted"], shortlisted)
    write_text(paths["replacement_log"], "")
    write_json(paths["latest_checkpoint"], latest_checkpoint)
    write_json(paths["milestone_status"], milestone_status)
    write_json(paths["active_run"], active_run)
    write_json(paths["reports_index"], {"reports": []})

    _upsert_topic_index(config, binding)
    _upsert_schedule_index(config)
    _upsert_model_registry(config)
    validate_topic(topic_id, strict=False)
    return {"topic_id": topic_id, "status": "ready"}


def validate_topic(topic_id: str, strict: bool = True) -> list[str]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    errors: list[str] = []
    errors.extend(_prefix("config", validate_data("topic_config", read_json(paths["config"]))))
    errors.extend(_prefix("notebook_binding", validate_data("notebook_binding", read_json(paths["notebook_binding"]))))
    errors.extend(_prefix("shortlisted", validate_data("shortlisted_sources", read_json(paths["shortlisted"]))))
    errors.extend(_prefix("active_run", validate_data("active_run", read_json(paths["active_run"]))))

    runs_root = paths["runs"]
    if runs_root.exists():
        for run_dir in runs_root.iterdir():
            if not run_dir.is_dir():
                continue
            run_files = run_paths(topic_id, run_dir.name)
            if run_files["token_usage"].exists():
                errors.extend(_prefix(f"runs/{run_dir.name}/token_usage", validate_data("token_usage", read_json(run_files["token_usage"]))))
            if run_files["events"].exists():
                errors.extend(_prefix(f"runs/{run_dir.name}/events", validate_jsonl_file("run_event", run_files["events"])))

    if strict:
        config = read_json(paths["config"])
        if config["status"] != "draft" and "## Stage 1" not in read_text(paths["study_plan"]):
            errors.append("study_plan: missing Stage 1 scaffold")
    return errors


def validate_all_topics() -> dict[str, list[str]]:
    ensure_runtime_layout()
    results: dict[str, list[str]] = {}
    for entry in sorted(TOPICS_ROOT.iterdir(), key=lambda path: path.name):
        if entry.is_dir():
            results[entry.name] = validate_topic(entry.name)
    return results


def topic_status(topic_id: str) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    checkpoint = read_json(paths["latest_checkpoint"])
    active_run = read_json(paths["active_run"])
    shortlist = read_json(paths["shortlisted"])["sources"]
    recent_runs = []
    for run_dir in sorted(paths["runs"].iterdir(), key=lambda path: path.name, reverse=True):
        if not run_dir.is_dir():
            continue
        run_files = run_paths(topic_id, run_dir.name)
        token_usage = read_json(run_files["token_usage"]) if run_files["token_usage"].exists() else {}
        recent_runs.append(
            {
                "run_id": run_dir.name,
                "consumed": token_usage.get("consumed"),
                "remaining_after": token_usage.get("remaining_after"),
            }
        )
        if len(recent_runs) >= 5:
            break
    return {
        "topic_id": topic_id,
        "topic_title": config.get("topic_title", topic_id),
        "status": config["status"],
        "trigger_mode": config["trigger_mode"],
        "model": config["authorization"]["model"],
        "token_cap": config["authorization"]["token_cap"],
        "notebook": binding,
        "shortlisted_count": len(shortlist),
        "active_run": active_run,
        "latest_checkpoint": checkpoint,
        "recent_runs": recent_runs,
    }


def configure_tools(
    topic_id: str,
    create_notebook_command: str,
    anything_to_notebooklm_command: str,
    notebooklm_query_command: str,
    token_budget_command: str,
) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    config = read_json(paths["config"])
    tooling = config.setdefault("tooling", {})
    if create_notebook_command:
        tooling["create_notebook_command"] = create_notebook_command
    if anything_to_notebooklm_command:
        tooling["anything_to_notebooklm_command"] = anything_to_notebooklm_command
    if notebooklm_query_command:
        tooling["notebooklm_query_command"] = notebooklm_query_command
    if token_budget_command:
        tooling["token_budget_command"] = token_budget_command
    write_json(paths["config"], config)
    return tooling


def provision_notebook(
    topic_id: str,
    execute: bool,
    command_template: Optional[str],
    notebook_id: str = "",
    notebook_url: str = "",
) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    command = command_template or config["tooling"].get("create_notebook_command", "")

    if notebook_id or notebook_url:
        return bind_notebook(topic_id, notebook_id, notebook_url, "reuse_existing")

    if not execute:
        return {
            "can_execute": bool(command),
            "command": command,
            "binding_mode": binding["binding_mode"],
        }
    if not command:
        raise TokenEaterError("no create_notebook_command configured")

    try:
        result, payload = run_json_template(
            command,
            {
                "topic_id": topic_id,
                "topic_title": config.get("topic_title", topic_id),
            },
        )
    except AdapterError as exc:
        raise TokenEaterError(str(exc)) from exc

    notebook_id = str(payload.get("notebook_id", ""))
    notebook_url = str(payload.get("notebook_url", ""))
    if not notebook_id and not notebook_url:
        raise TokenEaterError("create_notebook_command must return notebook_id or notebook_url")
    updated_binding = bind_notebook(topic_id, notebook_id, notebook_url, "reuse_existing")
    updated_binding["provision_command"] = result.command
    return updated_binding


def bind_notebook(topic_id: str, notebook_id: str, notebook_url: str, mode: str) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    binding = read_json(paths["notebook_binding"])
    config = read_json(paths["config"])
    binding["binding_mode"] = mode
    binding["notebook_id"] = notebook_id
    binding["notebook_url"] = notebook_url
    binding["last_verified_at"] = now_iso()
    config["notebook"]["mode"] = mode
    config["notebook"]["notebook_id"] = notebook_id
    config["notebook"]["notebook_url"] = notebook_url
    write_json(paths["notebook_binding"], binding)
    write_json(paths["config"], config)
    _upsert_topic_index(config, binding)
    return binding


def add_source(
    topic_id: str,
    title: str,
    url: str,
    source_type: str,
    reason: str,
    priority: int,
    shortlist: bool,
    replace_source_id: Optional[str] = None,
    query: str = "",
) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    source_id = slugify(f"{title}-{priority}")
    raw_entry = {
        "query": query,
        "title": title,
        "url": url,
        "source_type": source_type,
        "discovered_at": now_iso(),
        "relevance_hint": reason,
        "status": "raw",
    }
    append_jsonl(paths["raw_results"], raw_entry)

    if not shortlist:
        return {"source_id": source_id, "status": "raw"}

    shortlisted = read_json(paths["shortlisted"])
    sources = shortlisted["sources"]
    if any(existing["url"] == url for existing in sources):
        raise TokenEaterError(f"source already shortlisted: {url}")

    source_entry = {
        "source_id": source_id,
        "title": title,
        "url": url,
        "source_type": source_type,
        "priority": priority,
        "selected_reason": reason,
        "selected_at": now_iso(),
        "status": "shortlisted",
        "notes": "",
    }
    if len(sources) >= SOURCE_LIMIT:
        if not replace_source_id:
            raise TokenEaterError("shortlisted pool is full; provide --replace-source-id to swap a lower-priority source")
        replaced = next((item for item in sources if item["source_id"] == replace_source_id), None)
        if replaced is None:
            raise TokenEaterError(f"replace source id not found: {replace_source_id}")
        if replaced["priority"] > priority:
            raise TokenEaterError("replacement must not demote a higher-priority source")
        sources = [item for item in sources if item["source_id"] != replace_source_id]
        append_jsonl(
            paths["replacement_log"],
            {
                "replaced_at": now_iso(),
                "removed_source_id": replace_source_id,
                "added_source_id": source_id,
                "reason": f"replaced with higher-or-equal priority source ({priority})",
            },
        )

    sources.append(source_entry)
    sources.sort(key=lambda item: (-item["priority"], item["selected_at"]))
    shortlisted["sources"] = sources
    write_json(paths["shortlisted"], shortlisted)
    return {"source_id": source_id, "status": "shortlisted"}


def preflight(topic_id: str, remaining_budget_before: Optional[int], require_ready: bool = True) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    _require_topic(paths["root"], topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    active_run = read_json(paths["active_run"])
    errors = validate_topic(topic_id)
    if errors:
        raise TokenEaterError("schema validation failed:\n- " + "\n- ".join(errors))
    if config["status"] in {"paused", "terminated"}:
        raise TokenEaterError(f"topic is not runnable from status '{config['status']}'")
    if require_ready and config["status"] != "ready":
        raise TokenEaterError(f"topic must be in ready status to run; current status is '{config['status']}'")
    if active_run["status"] != "idle":
        raise TokenEaterError(f"topic already has an active run: {active_run['run_id']} ({active_run['status']})")
    if not binding["notebook_id"] and not binding["notebook_url"]:
        raise TokenEaterError("notebook binding is missing; run bind-notebook before starting")
    if remaining_budget_before is None:
        remaining_budget_before = read_budget(topic_id)
    if remaining_budget_before <= 0:
        raise TokenEaterError("remaining budget must be greater than 0")
    return {
        "config": config,
        "binding": binding,
        "remaining_budget_before": remaining_budget_before,
    }


def read_budget(topic_id: str) -> int:
    paths = topic_paths(topic_id)
    config = read_json(paths["config"])
    command_template = config["tooling"].get("token_budget_command", "")
    if not command_template:
        raise TokenEaterError("no token_budget_command configured; provide --remaining-budget-before explicitly")
    try:
        result = run_shell_template(command_template, {"topic_id": topic_id, "model": config["authorization"]["model"]})
    except AdapterError as exc:
        raise TokenEaterError(str(exc)) from exc
    try:
        return int(result.stdout.strip())
    except ValueError as exc:
        raise TokenEaterError(f"budget command did not return an integer: {result.stdout!r}") from exc


def start_run(topic_id: str, remaining_budget_before: Optional[int], confirm: bool, trigger_source: str) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    preflight_result = preflight(topic_id, remaining_budget_before)
    config = preflight_result["config"]
    if config["trigger_mode"] == "manual" and config["authorization"]["manual_requires_confirmation"] and not confirm:
        raise TokenEaterError("manual run requires --confirm")

    run_id = run_id_now()
    run_files = run_paths(topic_id, run_id)
    ensure_dir(run_files["artifacts"])

    remaining_budget_before = preflight_result["remaining_budget_before"]
    token_usage = {
        "budget_mode": config["authorization"]["budget_mode"],
        "model": config["authorization"]["model"],
        "token_cap": config["authorization"]["token_cap"],
        "remaining_before": remaining_budget_before,
        "consumed": 0,
        "remaining_after": remaining_budget_before,
        "squeeze_mode_triggered": _is_squeeze(config["authorization"]["token_cap"], remaining_budget_before),
    }
    notebook_sync = {
        "notebook_id": preflight_result["binding"]["notebook_id"],
        "updates": [],
    }
    write_json(run_files["active_sources"], {"sources": []})
    write_json(run_files["token_usage"], token_usage)
    write_json(run_files["notebook_sync"], notebook_sync)
    write_text(run_files["report"], "")
    write_text(run_files["run_md"], render_run_md(run_id, topic_id, config, trigger_source, token_usage))
    append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "run_started", "details": {"trigger_source": trigger_source}})
    append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "preflight_passed", "details": {"remaining_budget_before": remaining_budget_before}})
    if token_usage["squeeze_mode_triggered"]:
        append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "budget_squeeze_entered", "details": {"threshold_percent": SQUEEZE_THRESHOLD_PERCENT}})

    active_run = {"run_id": run_id, "status": "running"}
    config["status"] = "running"
    write_json(paths["active_run"], active_run)
    write_json(paths["config"], config)
    _upsert_topic_index(config, preflight_result["binding"])
    return {"run_id": run_id, "remaining_budget_before": remaining_budget_before}


def set_active_sources(topic_id: str, run_id: str, source_ids: list[str]) -> dict[str, Any]:
    shortlist = read_json(topic_paths(topic_id)["shortlisted"])["sources"]
    source_map = {item["source_id"]: item for item in shortlist}
    missing = [source_id for source_id in source_ids if source_id not in source_map]
    if missing:
        raise TokenEaterError(f"unknown source ids: {', '.join(missing)}")
    selected = [source_map[source_id] for source_id in source_ids]
    write_json(run_paths(topic_id, run_id)["active_sources"], {"sources": selected})
    return {"count": len(selected)}


def advance_run(
    topic_id: str,
    run_id: str,
    stage_id: str,
    subtask_id: str,
    milestone_id: str,
    event_type: str,
    resume_hint: str,
    details: dict[str, Any],
) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    run_files = run_paths(topic_id, run_id)
    _require_run(run_files["root"], run_id)
    checkpoint = {
        "run_id": run_id,
        "stage_id": stage_id,
        "subtask_id": subtask_id,
        "milestone_id": milestone_id,
        "resume_hint": resume_hint,
    }
    write_json(paths["latest_checkpoint"], checkpoint)
    append_jsonl(
        run_files["events"],
        {
            "timestamp": now_iso(),
            "event_type": event_type,
            "details": {
                "stage_id": stage_id,
                "subtask_id": subtask_id,
                "milestone_id": milestone_id,
                **details,
            },
        },
    )
    _update_run_markdown(run_files["run_md"], stage_id, subtask_id, milestone_id)
    return checkpoint


def sync_notebook(
    topic_id: str,
    run_id: str,
    artifact_path: str,
    source_title: str,
    artifact_kind: str,
    execute: bool,
    command_template: Optional[str],
) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    run_files = run_paths(topic_id, run_id)
    sync_data = read_json(run_files["notebook_sync"])

    artifact = Path(artifact_path).resolve()
    if not artifact.exists():
        raise TokenEaterError(f"artifact does not exist: {artifact}")

    command = command_template or config["tooling"].get("anything_to_notebooklm_command", "")
    result = None
    if execute:
        if not command:
            raise TokenEaterError("no anything-to-notebooklm command configured")
        try:
            result = run_shell_template(
                command,
                {
                    "topic_id": topic_id,
                    "run_id": run_id,
                    "artifact_path": str(artifact),
                    "title": source_title,
                    "notebook_id": binding["notebook_id"],
                    "notebook_url": binding["notebook_url"],
                    "artifact_kind": artifact_kind,
                },
            )
        except AdapterError as exc:
            raise TokenEaterError(str(exc)) from exc

    update = {
        "synced_at": now_iso(),
        "artifact_kind": artifact_kind,
        "local_path": str(artifact),
        "source_title": source_title,
        "executed": execute,
        "command": command,
        "returncode": result.returncode if result else None,
        "stdout": result.stdout if result else "",
        "stderr": result.stderr if result else "",
    }
    sync_data["updates"].append(update)
    write_json(run_files["notebook_sync"], sync_data)
    append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "notebook_updated", "details": update})
    return update


def notebook_query(topic_id: str, run_id: str, query: str, execute: bool, command_template: Optional[str]) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    run_files = run_paths(topic_id, run_id)
    command = command_template or config["tooling"].get("notebooklm_query_command", "")
    result = None
    if execute:
        if not command:
            raise TokenEaterError("no notebooklm_query_command configured")
        try:
            result = run_shell_template(
                command,
                {
                    "topic_id": topic_id,
                    "run_id": run_id,
                    "query": query,
                    "notebook_id": binding["notebook_id"],
                    "notebook_url": binding["notebook_url"],
                },
            )
        except AdapterError as exc:
            raise TokenEaterError(str(exc)) from exc
    record = {
        "timestamp": now_iso(),
        "event_type": "notebook_queried",
        "details": {
            "query": query,
            "executed": execute,
            "command": command,
            "stdout": result.stdout if result else "",
            "stderr": result.stderr if result else "",
        },
    }
    append_jsonl(run_files["events"], record)
    return record


def finish_run(topic_id: str, run_id: str, status: str, remaining_budget_after: Optional[int]) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    run_files = run_paths(topic_id, run_id)
    config = read_json(paths["config"])
    active_run = read_json(paths["active_run"])
    if active_run["run_id"] != run_id:
        raise TokenEaterError(f"run '{run_id}' is not the active run")
    token_usage = read_json(run_files["token_usage"])
    if remaining_budget_after is None:
        remaining_budget_after = token_usage["remaining_after"]
    if remaining_budget_after > token_usage["remaining_before"]:
        raise TokenEaterError("remaining budget after run cannot exceed the starting remaining budget")
    token_usage["remaining_after"] = remaining_budget_after
    token_usage["consumed"] = token_usage["remaining_before"] - remaining_budget_after
    token_usage["squeeze_mode_triggered"] = _is_squeeze(token_usage["token_cap"], remaining_budget_after)
    write_json(run_files["token_usage"], token_usage)
    append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "run_completed", "details": {"status": status}})
    active_run = {"run_id": "", "status": "idle"}
    config["status"] = status
    write_json(paths["active_run"], active_run)
    write_json(paths["config"], config)
    _upsert_topic_index(config, read_json(paths["notebook_binding"]))
    return token_usage


def control_topic(topic_id: str, action: str, reason: str = "") -> dict[str, Any]:
    paths = topic_paths(topic_id)
    config = read_json(paths["config"])
    active_run = read_json(paths["active_run"])
    event_type = {
        "pause": "run_paused",
        "resume": "preflight_passed",
        "terminate": "run_terminated",
        "stop": "run_stopped",
        "mark-ready": "preflight_passed",
    }[action]

    if action == "resume":
        config["status"] = "ready"
        active_run = {"run_id": "", "status": "idle"}
    elif action == "mark-ready":
        config["status"] = "ready"
    elif action == "pause":
        config["status"] = "paused"
        if active_run["run_id"]:
            active_run["status"] = "paused"
    elif action == "terminate":
        config["status"] = "terminated"
        if active_run["run_id"]:
            active_run["status"] = "terminated"
    elif action == "stop":
        config["status"] = "stopped_current_run"
        if active_run["run_id"]:
            active_run["status"] = "stopped_current_run"

    write_json(paths["config"], config)
    write_json(paths["active_run"], active_run)
    _upsert_topic_index(config, read_json(paths["notebook_binding"]))
    if active_run["run_id"]:
        append_jsonl(run_paths(topic_id, active_run["run_id"])["events"], {"timestamp": now_iso(), "event_type": event_type, "details": {"reason": reason}})
    return {"status": config["status"], "active_run": active_run}


def generate_report(topic_id: str, run_id: str, upload: bool, command_template: Optional[str]) -> dict[str, Any]:
    paths = topic_paths(topic_id)
    config = read_json(paths["config"])
    binding = read_json(paths["notebook_binding"])
    run_files = run_paths(topic_id, run_id)
    token_usage = read_json(run_files["token_usage"])
    checkpoint = read_json(paths["latest_checkpoint"])
    shortlist = read_json(paths["shortlisted"])["sources"]
    active_sources = read_json(run_files["active_sources"])["sources"]
    notebook_updates = load_notebook_updates(run_files["notebook_sync"])
    run_window = _derive_run_window(run_files["events"])
    notebook_location = binding["notebook_url"] or binding["notebook_id"] or "not bound"
    report_text = build_daily_report(
        topic_title=config.get("topic_title", topic_id),
        run_id=run_id,
        run_window=run_window,
        model=config["authorization"]["model"],
        token_usage=token_usage,
        current_milestone=checkpoint.get("milestone_id", ""),
        notebook_location=notebook_location,
        shortlisted_sources=shortlist,
        active_sources=active_sources,
        events_path=run_files["events"],
        notebook_updates=notebook_updates,
    )
    write_text(run_files["report"], report_text)

    reports_index = read_json(paths["reports_index"])
    report_name = f"{run_id}.md"
    report_archive_path = paths["root"] / "reports" / report_name
    write_text(report_archive_path, report_text)
    reports_index["reports"].append({"run_id": run_id, "path": str(report_archive_path), "generated_at": now_iso()})
    write_json(paths["reports_index"], reports_index)
    append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "report_generated", "details": {"path": str(report_archive_path)}})

    upload_result = None
    if upload:
        upload_result = sync_notebook(
            topic_id=topic_id,
            run_id=run_id,
            artifact_path=str(run_files["report"]),
            source_title=f"Daily Report - {config.get('topic_title', topic_id)} - {run_id}",
            artifact_kind="report",
            execute=True,
            command_template=command_template,
        )
        append_jsonl(run_files["events"], {"timestamp": now_iso(), "event_type": "report_uploaded", "details": {"path": str(run_files["report"])}})
    return {"report_path": str(run_files["report"]), "archived_report_path": str(report_archive_path), "uploaded": bool(upload_result)}


def list_topics() -> list[dict[str, Any]]:
    ensure_runtime_layout()
    return read_json(GLOBAL_ROOT / "topic_index.json")["topics"]


def render_request_md(config: dict[str, Any]) -> str:
    return f"""# Topic Request

- Topic: {config['topic_title']}
- Trigger mode: {config['trigger_mode']}
- Schedule: {config['schedule']['time']}
- Timezone: {config['schedule']['timezone']}
- Budget mode: {config['authorization']['budget_mode']}
- Model: {config['authorization']['model']}
- Token cap: {config['authorization']['token_cap']}
- Language focus: {config['scope']['language_focus']}
- Content type scope: {', '.join(config['scope']['content_types'])}
- Notebook strategy: {config['notebook']['mode']}
- Wait for start signal after planning: {bool_text(config['execution']['wait_for_start_signal'])}
"""


def render_run_md(run_id: str, topic_id: str, config: dict[str, Any], trigger_source: str, token_usage: dict[str, Any]) -> str:
    return f"""# Run

- Run id: {run_id}
- Topic id: {topic_id}
- Started at: {now_iso()}
- Ended at:
- Trigger source: {trigger_source}
- Model: {config['authorization']['model']}
- Token cap: {config['authorization']['token_cap']}
- Remaining budget before run: {token_usage['remaining_before']}
- Remaining budget after run: {token_usage['remaining_after']}
- Status: running
- Current stage:
- Current subtask:
- Current milestone:
- Notebook updates: 0
- Report uploaded: no
"""


def _update_run_markdown(run_md_path: Path, stage_id: str, subtask_id: str, milestone_id: str) -> None:
    text = read_text(run_md_path)
    replacements = {
        "- Current stage:": f"- Current stage: {stage_id}",
        "- Current subtask:": f"- Current subtask: {subtask_id}",
        "- Current milestone:": f"- Current milestone: {milestone_id}",
    }
    for prefix, replacement in replacements.items():
        text = _replace_line(text, prefix, replacement)
    write_text(run_md_path, text)


def _replace_line(text: str, prefix: str, new_line: str) -> str:
    lines = text.splitlines()
    updated = [new_line if line.startswith(prefix) else line for line in lines]
    return "\n".join(updated) + "\n"


def _derive_run_window(events_path: Path) -> str:
    events = read_jsonl(events_path)
    if not events:
        return "unknown"
    return f"{events[0]['timestamp']} -> {events[-1]['timestamp']}"


def _upsert_topic_index(config: dict[str, Any], binding: dict[str, Any]) -> None:
    index_path = GLOBAL_ROOT / "topic_index.json"
    index = read_json(index_path)
    topics = [entry for entry in index["topics"] if entry["topic_id"] != config["topic_id"]]
    topics.append(
        {
            "topic_id": config["topic_id"],
            "topic_title": config.get("topic_title", config["topic_id"]),
            "status": config["status"],
            "trigger_mode": config["trigger_mode"],
            "created_at": now_iso(),
            "model": config["authorization"]["model"],
            "notebook_id": binding["notebook_id"],
            "notebook_url": binding["notebook_url"],
        }
    )
    index["topics"] = sorted(topics, key=lambda item: item["topic_id"])
    write_json(index_path, index)


def _upsert_schedule_index(config: dict[str, Any]) -> None:
    index_path = GLOBAL_ROOT / "schedule_index.json"
    index = read_json(index_path)
    schedules = [entry for entry in index["schedules"] if entry["topic_id"] != config["topic_id"]]
    if config["trigger_mode"] == "scheduled":
        schedules.append(
            {
                "topic_id": config["topic_id"],
                "time": config["schedule"]["time"],
                "timezone": config["schedule"]["timezone"],
                "active": True,
            }
        )
    index["schedules"] = sorted(schedules, key=lambda item: item["topic_id"])
    write_json(index_path, index)


def _upsert_model_registry(config: dict[str, Any]) -> None:
    registry_path = GLOBAL_ROOT / "model_budget_registry.json"
    registry = read_json(registry_path)
    models = [entry for entry in registry["models"] if entry["topic_id"] != config["topic_id"]]
    models.append(
        {
            "topic_id": config["topic_id"],
            "budget_mode": config["authorization"]["budget_mode"],
            "model": config["authorization"]["model"],
            "token_cap": config["authorization"]["token_cap"],
        }
    )
    registry["models"] = sorted(models, key=lambda item: item["topic_id"])
    write_json(registry_path, registry)


def _require_topic(path: Path, topic_id: str) -> None:
    if not path.exists():
        raise TokenEaterError(f"topic '{topic_id}' does not exist")


def _require_run(path: Path, run_id: str) -> None:
    if not path.exists():
        raise TokenEaterError(f"run '{run_id}' does not exist")


def _prefix(prefix: str, errors: list[str]) -> list[str]:
    return [f"{prefix}: {error}" for error in errors]


def _is_squeeze(token_cap: int, remaining: int) -> bool:
    if token_cap <= 0:
        return False
    return (remaining / token_cap) * 100 < SQUEEZE_THRESHOLD_PERCENT


def _ensure_global_file(path: Path, default: dict[str, Any]) -> None:
    if not path.exists():
        write_json(path, default)

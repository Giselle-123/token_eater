from __future__ import annotations

import argparse
import json
import sys
from typing import Optional

from .store import (
    TokenEaterError,
    add_source,
    advance_run,
    bind_notebook,
    configure_tools,
    control_topic,
    finish_run,
    generate_report,
    init_topic,
    list_topics,
    notebook_query,
    preflight,
    provision_notebook,
    read_budget,
    set_active_sources,
    start_run,
    topic_status,
    sync_notebook,
    validate_all_topics,
    validate_topic,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="token_eater MVP CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-topic", help="Initialize a topic workspace")
    init_parser.add_argument("--topic", required=True)
    init_parser.add_argument("--topic-id")
    init_parser.add_argument("--trigger-mode", choices=["manual", "scheduled"], required=True)
    init_parser.add_argument("--schedule-time", default="")
    init_parser.add_argument("--timezone", default="")
    init_parser.add_argument("--budget-mode", choices=["coding_plan", "api"], required=True)
    init_parser.add_argument("--model", required=True)
    init_parser.add_argument("--token-cap", type=int, required=True)
    init_parser.add_argument("--language-focus", required=True)
    init_parser.add_argument("--content-types", required=True, help="Comma-separated list")
    init_parser.add_argument("--notebook-mode", choices=["create_new", "reuse_existing"], required=True)
    init_parser.add_argument("--notebook-id", default="")
    init_parser.add_argument("--notebook-url", default="")
    init_parser.add_argument("--wait-for-start-signal", action="store_true")
    init_parser.add_argument("--create-notebook-command", default="")
    init_parser.add_argument("--anything-to-notebooklm-command", default="")
    init_parser.add_argument("--notebooklm-query-command", default="")
    init_parser.add_argument("--token-budget-command", default="")

    validate_parser = subparsers.add_parser("validate-topic", help="Validate topic files")
    validate_parser.add_argument("--topic-id", required=True)

    subparsers.add_parser("validate-all", help="Validate every topic under data/topics")

    list_parser = subparsers.add_parser("list-topics", help="List configured topics")
    list_parser.set_defaults(no_args=True)

    status_parser = subparsers.add_parser("status", help="Show topic status, checkpoint, and recent runs")
    status_parser.add_argument("--topic-id", required=True)

    bind_parser = subparsers.add_parser("bind-notebook", help="Bind or update notebook metadata")
    bind_parser.add_argument("--topic-id", required=True)
    bind_parser.add_argument("--mode", choices=["create_new", "reuse_existing"], required=True)
    bind_parser.add_argument("--notebook-id", default="")
    bind_parser.add_argument("--notebook-url", default="")

    tools_parser = subparsers.add_parser("configure-tools", help="Store notebook and budget command templates")
    tools_parser.add_argument("--topic-id", required=True)
    tools_parser.add_argument("--create-notebook-command", default="")
    tools_parser.add_argument("--anything-to-notebooklm-command", default="")
    tools_parser.add_argument("--notebooklm-query-command", default="")
    tools_parser.add_argument("--token-budget-command", default="")

    provision_parser = subparsers.add_parser("provision-notebook", help="Create or finalize notebook binding")
    provision_parser.add_argument("--topic-id", required=True)
    provision_parser.add_argument("--execute", action="store_true")
    provision_parser.add_argument("--tool-command")
    provision_parser.add_argument("--notebook-id", default="")
    provision_parser.add_argument("--notebook-url", default="")

    source_parser = subparsers.add_parser("add-source", help="Add a raw result and optionally shortlist it")
    source_parser.add_argument("--topic-id", required=True)
    source_parser.add_argument("--title", required=True)
    source_parser.add_argument("--url", required=True)
    source_parser.add_argument("--source-type", required=True)
    source_parser.add_argument("--reason", required=True)
    source_parser.add_argument("--priority", type=int, required=True)
    source_parser.add_argument("--query", default="")
    source_parser.add_argument("--shortlist", action="store_true")
    source_parser.add_argument("--replace-source-id")

    preflight_parser = subparsers.add_parser("preflight", help="Run preflight checks")
    preflight_parser.add_argument("--topic-id", required=True)
    preflight_parser.add_argument("--remaining-budget-before", type=int)

    budget_parser = subparsers.add_parser("read-budget", help="Read remaining budget through the configured command")
    budget_parser.add_argument("--topic-id", required=True)

    start_parser = subparsers.add_parser("start-run", help="Start a new run")
    start_parser.add_argument("--topic-id", required=True)
    start_parser.add_argument("--remaining-budget-before", type=int)
    start_parser.add_argument("--trigger-source", choices=["manual", "scheduled", "resume"], default="manual")
    start_parser.add_argument("--confirm", action="store_true")

    active_parser = subparsers.add_parser("set-active-sources", help="Select active sources for a run")
    active_parser.add_argument("--topic-id", required=True)
    active_parser.add_argument("--run-id", required=True)
    active_parser.add_argument("--source-id", action="append", required=True)

    advance_parser = subparsers.add_parser("advance-run", help="Update run checkpoint and append an event")
    advance_parser.add_argument("--topic-id", required=True)
    advance_parser.add_argument("--run-id", required=True)
    advance_parser.add_argument("--stage-id", required=True)
    advance_parser.add_argument("--subtask-id", required=True)
    advance_parser.add_argument("--milestone-id", required=True)
    advance_parser.add_argument(
        "--event-type",
        required=True,
        choices=["subtask_started", "subtask_completed", "milestone_passed", "milestone_failed"],
    )
    advance_parser.add_argument("--resume-hint", default="")
    advance_parser.add_argument("--details-json", default="{}")

    sync_parser = subparsers.add_parser("sync-notebook", help="Record or execute a notebook sync operation")
    sync_parser.add_argument("--topic-id", required=True)
    sync_parser.add_argument("--run-id", required=True)
    sync_parser.add_argument("--artifact-path", required=True)
    sync_parser.add_argument("--source-title", required=True)
    sync_parser.add_argument("--artifact-kind", default="summary")
    sync_parser.add_argument("--execute", action="store_true")
    sync_parser.add_argument("--tool-command")

    query_parser = subparsers.add_parser("notebook-query", help="Record or execute a notebook query")
    query_parser.add_argument("--topic-id", required=True)
    query_parser.add_argument("--run-id", required=True)
    query_parser.add_argument("--query", required=True)
    query_parser.add_argument("--execute", action="store_true")
    query_parser.add_argument("--tool-command")

    finish_parser = subparsers.add_parser("finish-run", help="Finish a run and finalize token accounting")
    finish_parser.add_argument("--topic-id", required=True)
    finish_parser.add_argument("--run-id", required=True)
    finish_parser.add_argument(
        "--status",
        required=True,
        choices=["completed", "blocked", "paused", "stopped_current_run", "terminated", "exhausted"],
    )
    finish_parser.add_argument("--remaining-budget-after", type=int)

    control_parser = subparsers.add_parser("control-topic", help="Pause, resume, stop, terminate, or mark a topic ready")
    control_parser.add_argument("--topic-id", required=True)
    control_parser.add_argument("--action", required=True, choices=["pause", "resume", "terminate", "stop", "mark-ready"])
    control_parser.add_argument("--reason", default="")

    report_parser = subparsers.add_parser("generate-report", help="Generate a run report")
    report_parser.add_argument("--topic-id", required=True)
    report_parser.add_argument("--run-id", required=True)
    report_parser.add_argument("--upload", action="store_true")
    report_parser.add_argument("--tool-command")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init-topic":
            result = init_topic(args)
        elif args.command == "validate-topic":
            errors = validate_topic(args.topic_id)
            result = {"ok": not errors, "errors": errors}
        elif args.command == "validate-all":
            result = {"topics": validate_all_topics()}
        elif args.command == "list-topics":
            result = {"topics": list_topics()}
        elif args.command == "status":
            result = topic_status(args.topic_id)
        elif args.command == "bind-notebook":
            result = bind_notebook(args.topic_id, args.notebook_id, args.notebook_url, args.mode)
        elif args.command == "configure-tools":
            result = configure_tools(
                args.topic_id,
                args.create_notebook_command,
                args.anything_to_notebooklm_command,
                args.notebooklm_query_command,
                args.token_budget_command,
            )
        elif args.command == "provision-notebook":
            result = provision_notebook(
                args.topic_id,
                args.execute,
                args.tool_command,
                notebook_id=args.notebook_id,
                notebook_url=args.notebook_url,
            )
        elif args.command == "add-source":
            result = add_source(
                topic_id=args.topic_id,
                title=args.title,
                url=args.url,
                source_type=args.source_type,
                reason=args.reason,
                priority=args.priority,
                shortlist=args.shortlist,
                replace_source_id=args.replace_source_id,
                query=args.query,
            )
        elif args.command == "preflight":
            result = preflight(args.topic_id, args.remaining_budget_before)
        elif args.command == "read-budget":
            result = {"remaining_budget": read_budget(args.topic_id)}
        elif args.command == "start-run":
            result = start_run(args.topic_id, args.remaining_budget_before, args.confirm, args.trigger_source)
        elif args.command == "set-active-sources":
            result = set_active_sources(args.topic_id, args.run_id, args.source_id)
        elif args.command == "advance-run":
            result = advance_run(
                topic_id=args.topic_id,
                run_id=args.run_id,
                stage_id=args.stage_id,
                subtask_id=args.subtask_id,
                milestone_id=args.milestone_id,
                event_type=args.event_type,
                resume_hint=args.resume_hint,
                details=json.loads(args.details_json),
            )
        elif args.command == "sync-notebook":
            result = sync_notebook(
                topic_id=args.topic_id,
                run_id=args.run_id,
                artifact_path=args.artifact_path,
                source_title=args.source_title,
                artifact_kind=args.artifact_kind,
                execute=args.execute,
                command_template=args.tool_command,
            )
        elif args.command == "notebook-query":
            result = notebook_query(args.topic_id, args.run_id, args.query, args.execute, args.tool_command)
        elif args.command == "finish-run":
            result = finish_run(args.topic_id, args.run_id, args.status, args.remaining_budget_after)
        elif args.command == "control-topic":
            result = control_topic(args.topic_id, args.action, args.reason)
        elif args.command == "generate-report":
            result = generate_report(args.topic_id, args.run_id, args.upload, args.tool_command)
        else:
            raise TokenEaterError(f"unknown command: {args.command}")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except TokenEaterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

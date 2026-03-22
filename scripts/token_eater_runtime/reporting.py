from __future__ import annotations

from collections import Counter
from pathlib import Path

from .utils import read_json, read_jsonl


def build_daily_report(
    topic_title: str,
    run_id: str,
    run_window: str,
    model: str,
    token_usage: dict,
    current_milestone: str,
    notebook_location: str,
    shortlisted_sources: list[dict],
    active_sources: list[dict],
    events_path: Path,
    notebook_updates: list[dict],
) -> str:
    events = read_jsonl(events_path)
    event_counts = Counter(event["event_type"] for event in events)
    top_sources = active_sources[:5] or shortlisted_sources[:5]
    learning_logic = _derive_learning_logic(events)
    top_outcomes = _derive_top_outcomes(events, notebook_updates, current_milestone)

    sources_block = "\n".join(
        [
            f"- {src.get('title', 'Untitled')} | {src.get('source_type', 'unknown')} | {src.get('selected_reason', 'no reason recorded')} | {src.get('url', '')}"
            for src in top_sources
        ]
    ) or "- No sources recorded for this run."

    key_results = [
        f"- Subtasks started: {event_counts.get('subtask_started', 0)}",
        f"- Subtasks completed: {event_counts.get('subtask_completed', 0)}",
        f"- Milestones passed: {event_counts.get('milestone_passed', 0)}",
        f"- Milestones failed: {event_counts.get('milestone_failed', 0)}",
        f"- Notebook updates this run: {len(notebook_updates)}",
    ]

    return f"""# Daily Report

## Executive Summary

- Topic: {topic_title}
- Run window: {run_window}
- Model used: {model}
- Tokens consumed: {token_usage.get('consumed', 0)}
- Current milestone status: {current_milestone or 'not set'}
- One-sentence overall progress: {top_outcomes[0]}
- Top 3 key outcomes:
  - {top_outcomes[0]}
  - {top_outcomes[1]}
  - {top_outcomes[2]}
- This run's learning logic / prioritization: {learning_logic}
- Notebook location: {notebook_location}
- Jump links for all content generated in this run: report.md, token_usage.json, notebook_sync.json, events.jsonl

## Sources Reviewed

- Raw search count: unknown in this run summary
- Shortlisted source count: {len(shortlisted_sources)}
- Active source count in this run: {len(active_sources)}
- Top sources reviewed this run:
{sources_block}

## Key Results

{chr(10).join(key_results)}

## Open Gaps And Next Step

- Current most important unresolved issue: complete or validate the next milestone gate if it is still open
- Current weakest areas: any source gaps or failed validations recorded in events
- Suggested next step: continue from the latest checkpoint and prioritize the smallest subtask needed for validation
- Need more search / notebook / validation: decide from the latest checkpoint and milestone outcome
"""


def load_notebook_updates(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = read_json(path)
    return data.get("updates", [])


def _derive_learning_logic(events: list[dict]) -> str:
    if not events:
        return "No events were recorded."
    if any(event["event_type"] == "budget_squeeze_entered" for event in events):
        return "The run prioritized closing loops under budget pressure and compressing knowledge."
    if any(event["event_type"] == "milestone_failed" for event in events):
        return "The run focused on corrective follow-up after a failed validation gate."
    return "The run moved top-down from subtask execution into validation and notebook updates."


def _derive_top_outcomes(events: list[dict], notebook_updates: list[dict], current_milestone: str) -> list[str]:
    outcomes: list[str] = []
    if notebook_updates:
        outcomes.append(f"{len(notebook_updates)} notebook update(s) were recorded for this run.")
    if current_milestone:
        outcomes.append(f"The run ended with milestone context set to {current_milestone}.")
    if any(event["event_type"] == "milestone_passed" for event in events):
        outcomes.append("At least one milestone gate passed during the run.")
    elif any(event["event_type"] == "milestone_failed" for event in events):
        outcomes.append("A milestone gate failed and the run preserved a correction path.")
    if any(event["event_type"] == "subtask_completed" for event in events):
        outcomes.append("The run completed at least one tracked subtask.")
    if not outcomes:
        outcomes.append("The run established baseline execution records without enough events for richer synthesis.")
    while len(outcomes) < 3:
        outcomes.append("Additional progress will become clearer as more run events are recorded.")
    return outcomes[:3]


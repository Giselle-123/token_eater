from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any


class AdapterError(RuntimeError):
    pass


@dataclass
class AdapterResult:
    command: str
    stdout: str
    stderr: str
    returncode: int


def run_shell_template(command_template: str, context: dict[str, Any]) -> AdapterResult:
    command = command_template
    for key, value in context.items():
        command = command.replace(f"{{{key}}}", str(value))
    completed = subprocess.run(command, shell=True, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise AdapterError(
            f"command failed with exit code {completed.returncode}: {command}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
        )
    return AdapterResult(
        command=command,
        stdout=completed.stdout,
        stderr=completed.stderr,
        returncode=completed.returncode,
    )


def run_json_template(command_template: str, context: dict[str, Any]) -> tuple[AdapterResult, dict[str, Any]]:
    result = run_shell_template(command_template, context)
    try:
        payload = json.loads(result.stdout.strip() or "{}")
    except json.JSONDecodeError as exc:
        raise AdapterError(f"command did not return valid JSON: {result.stdout!r}") from exc
    if not isinstance(payload, dict):
        raise AdapterError("JSON command must return an object")
    return result, payload

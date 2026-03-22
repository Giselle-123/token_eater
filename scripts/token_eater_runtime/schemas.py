from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .constants import SCHEMAS_ROOT
from .utils import read_jsonl


SCHEMA_FILES = {
    "topic_config": "topic_config.schema.json",
    "notebook_binding": "notebook_binding.schema.json",
    "shortlisted_sources": "shortlisted_sources.schema.json",
    "active_run": "active_run.schema.json",
    "run_event": "run_event.schema.json",
    "token_usage": "token_usage.schema.json",
}


def _load_schema(name: str) -> dict[str, Any]:
    schema_path = SCHEMAS_ROOT / SCHEMA_FILES[name]
    with schema_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


VALIDATORS = {name: Draft202012Validator(_load_schema(name)) for name in SCHEMA_FILES}


def validate_data(name: str, data: Any) -> list[str]:
    validator = VALIDATORS[name]
    errors = sorted(validator.iter_errors(data), key=lambda err: list(err.absolute_path))
    return [_format_error(err.absolute_path, err.message) for err in errors]


def validate_jsonl_file(name: str, path: Path) -> list[str]:
    errors: list[str] = []
    for index, item in enumerate(read_jsonl(path), start=1):
        item_errors = validate_data(name, item)
        for err in item_errors:
            errors.append(f"line {index}: {err}")
    return errors


def _format_error(path: Any, message: str) -> str:
    if not path:
        return message
    joined = ".".join(str(part) for part in path)
    return f"{joined}: {message}"


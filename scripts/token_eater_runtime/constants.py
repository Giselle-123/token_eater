from __future__ import annotations

import os
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[2]
WORK_ROOT = Path(os.getenv("TOKEN_EATER_HOME", APP_ROOT)).resolve()

DATA_ROOT = WORK_ROOT / "data"
GLOBAL_ROOT = DATA_ROOT / "global"
TOPICS_ROOT = DATA_ROOT / "topics"

SCHEMAS_ROOT = APP_ROOT / "schemas"
TEMPLATES_ROOT = APP_ROOT / "templates"

SOURCE_LIMIT = 50
SQUEEZE_THRESHOLD_PERCENT = 5


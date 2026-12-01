"""The bundled sample report (works offline, needs no web framework)."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources

from repo_inspector.schemas.report import ProjectReport


@lru_cache(maxsize=1)
def load_sample_report() -> ProjectReport:
    text = (resources.files("repo_inspector") / "data" / "sample_report.json").read_text(encoding="utf-8")
    return ProjectReport.model_validate(json.loads(text))

"""Plain-English wording for reports. Mirrors client/.../presentation/plain_language.dart.

Keep the two in step: the same inputs must give the same words and the same score.
"""

from __future__ import annotations

from repo_inspector.schemas.analysis import Dependency, DetectedSignal, Finding
from repo_inspector.schemas.report import ProjectReport

PRIORITY_ORDER = ["high", "medium", "low", "info"]
PRIORITY_LABELS = {
    "high": "Fix now",
    "medium": "Worth fixing",
    "low": "Minor",
    "info": "Good to know",
}


def priority_label(severity: str) -> str:
    return PRIORITY_LABELS.get(severity, PRIORITY_LABELS["info"])


def _rank(severity: str) -> int:
    return PRIORITY_ORDER.index(severity) if severity in PRIORITY_ORDER else len(PRIORITY_ORDER)


def issues_of(report: ProjectReport) -> list[Finding]:
    """Things to act on, highest priority first (stable within a priority)."""
    return sorted((f for f in report.findings if f.severity != "info"), key=lambda f: _rank(f.severity))


def notes_of(report: ProjectReport) -> list[Finding]:
    return [f for f in report.findings if f.severity == "info"]


def health_score(severity_counts: dict[str, int]) -> int:
    """0-100 rough guide from finding severities. Not a guarantee."""
    raw = 100 - 18 * severity_counts.get("high", 0) - 8 * severity_counts.get("medium", 0) - 3 * severity_counts.get("low", 0)
    return max(0, min(100, raw))


def score_verdict(score: int) -> str:
    if score >= 85:
        return "Looks healthy"
    if score >= 65:
        return "A few things to fix"
    if score >= 40:
        return "Needs attention"
    return "Needs work"


def score_sentence(severity_counts: dict[str, int]) -> str:
    high = severity_counts.get("high", 0)
    medium = severity_counts.get("medium", 0)
    low = severity_counts.get("low", 0)
    total = high + medium + low
    if total == 0:
        return "No problems were found in the files we looked at."
    parts = []
    if high:
        parts.append(f"{high} to fix now")
    if medium:
        parts.append(f"{medium} worth fixing")
    if low:
        parts.append(f"{low} minor")
    return f"{total} {'thing' if total == 1 else 'things'} to look at: {', '.join(parts)}."


def join_natural(items: list[str], max_items: int = 4) -> str:
    """'a, b and c' (at most ``max_items`` names, then 'and N more')."""
    if not items:
        return ""
    shown = list(items[:max_items])
    extra = len(items) - len(shown)
    if extra > 0:
        return f"{', '.join(shown)} and {extra} more"
    if len(shown) == 1:
        return shown[0]
    return f"{', '.join(shown[:-1])} and {shown[-1]}"


def _with_article(phrase: str, proper_nouns: set[str]) -> str:
    if not phrase:
        return phrase
    import re

    first_word = re.split(r"[\s/-]", phrase)[0].lower()
    text = phrase if first_word in proper_nouns else phrase[0].lower() + phrase[1:]
    article = "an" if text[0].lower() in "aeiou" else "a"
    return f"{article} {text}"


def describe_project(report: ProjectReport) -> str:
    """'A full-stack application written in Dart and Python, using FastAPI and Flutter.'"""
    languages = [s.name for s in report.technologies.languages]
    frameworks = [s.name for s in report.technologies.frameworks]
    proper = {name.lower() for name in languages + frameworks}
    kind = _with_article(report.overview.primary_classification, proper)
    text = kind[0].upper() + kind[1:]
    if languages:
        text += f" written in {join_natural(languages, 3)}"
    if frameworks:
        text += (", using " if languages else " using ") + join_natural(frameworks, 3)
    return text + "."


def found_or_not(signals: list[DetectedSignal]) -> str:
    return "Not found" if not signals else join_natural([s.name for s in signals])


def category_name(category: str) -> str:
    spaced = category.replace("_", " ")
    return spaced[:1].upper() + spaced[1:]


def group_dependencies(dependencies: list[Dependency]) -> dict[str, list[Dependency]]:
    order = {"runtime": 0, "dev": 1, "optional": 2}
    groups: dict[str, list[Dependency]] = {}
    for dependency in dependencies:
        groups.setdefault(dependency.ecosystem, []).append(dependency)
    for items in groups.values():
        items.sort(key=lambda d: (order.get(d.kind, 3), d.name))
    return groups

"""Text exports of a ProjectReport. Mirrors client/.../presentation/report_export.dart."""

from __future__ import annotations

from repo_inspector.schemas.analysis import DetectedSignal
from repo_inspector.schemas.report import ProjectReport
from repo_inspector.services.plain_language import (
    describe_project,
    found_or_not,
    group_dependencies,
    health_score,
    issues_of,
    notes_of,
    priority_label,
    score_sentence,
    score_verdict,
)

__all__ = ["health_score", "render_markdown", "render_summary", "render_terminal"]


def _cell(value: str | None) -> str:
    return (value or "-").replace("|", "\\|").replace("\n", " ")


def _bullets(items: list[str], empty: str = "_None._") -> list[str]:
    return [f"- {item}" for item in items] or [empty]


def _names(signals: list[DetectedSignal]) -> str:
    return ", ".join(s.name for s in signals) or "none detected"


def render_summary(report: ProjectReport) -> str:
    """A short, paste-anywhere summary."""
    score = health_score(report.health_summary.severity_counts)
    lines = [
        report.repository.full_name,
        describe_project(report),
        f"Health: {score}/100 ({score_verdict(score)}). {score_sentence(report.health_summary.severity_counts)}",
    ]
    issues = issues_of(report)
    if issues:
        lines += ["", "Look at first:"]
        lines += [f"- [{priority_label(i.severity)}] {i.title}" for i in issues[:3]]
    lines += ["", "Rough guide from automatic, read-only checks. Code was never run."]
    return "\n".join(lines)


def render_terminal(report: ProjectReport) -> str:
    """A compact, human-friendly summary for the terminal."""
    counts = report.health_summary.severity_counts
    score = health_score(counts)
    structure = report.project_structure
    tick = lambda ok: "yes" if ok else "no"  # noqa: E731
    lines = [
        f"{report.repository.full_name}",
        describe_project(report),
        "",
        f"Health  {score}/100  {score_verdict(score)}",
        f"        {score_sentence(counts)}",
        "",
    ]
    issues = issues_of(report)
    if issues:
        lines.append("Look at first")
        for issue in issues[:5]:
            lines.append(f"  [{priority_label(issue.severity)}] {issue.title}")
            where = (issue.affected_paths or issue.evidence)[:2]
            if where:
                lines.append(f"      {', '.join(where)}")
        if len(issues) > 5:
            lines.append(f"  ...and {len(issues) - 5} more (use --format markdown)")
        lines.append("")
    lines += [
        f"Built with  {_names(report.technologies.languages)} | {_names(report.technologies.frameworks)}",
        f"Includes    API: {found_or_not(report.api.signals)} | Login: {found_or_not(report.authentication.signals)} | Database: {found_or_not(report.data.databases)}",
        f"Essentials  tests {tick(structure.has_tests)}, docs {tick(structure.has_docs)}, CI {tick(structure.has_ci)}, docker {tick(structure.has_docker)}",
        f"Packages    {len(report.dependencies)} declared",
        "",
        "Full report: --format markdown or --format json. A rough guide from read-only checks; code was never run.",
    ]
    return "\n".join(lines)


def render_markdown(report: ProjectReport) -> str:
    repo = report.repository
    score = health_score(report.health_summary.severity_counts)
    lines = [f"# Repository report: {repo.full_name}", ""]
    if repo.description:
        lines += [f"> {repo.description}", ""]
    if repo.source == "local":
        lines += ["_Source: local analysis (folder or ZIP). GitHub details are not available._", ""]
    else:
        lines += [f"<{repo.html_url}>", ""]

    lines += [
        "## Summary", "", describe_project(report), "",
        "| | |", "| --- | --- |",
        f"| Health | {score}/100 - {score_verdict(score)} |",
        f"| Findings | {report.health_summary.total_findings} |",
    ]
    if repo.source != "local":
        lines.append(f"| Stars / forks | {repo.stars} / {repo.forks} |")
    lines += ["", "_The score is a rough guide from automatic checks, not a guarantee of quality._", "", "## Issues", ""]

    issues = issues_of(report)
    if not issues:
        lines += ["No problems were found in the files we looked at.", ""]
    for issue in issues:
        lines += [f"### [{priority_label(issue.severity)}] {issue.title}", "", issue.summary, ""]
        if issue.why_it_matters:
            lines += [f"**Why it matters:** {issue.why_it_matters}", ""]
        action = issue.recommended_action or issue.recommendation
        if action:
            lines += [f"**What to do:** {action}", ""]
        lines += ["Where:", ""] + [f"- `{item}`" for item in issue.evidence] + [""]

    notes = notes_of(report)
    if notes:
        lines += ["## Good to know", ""] + [f"- {note.title}" for note in notes] + [""]

    tech = report.technologies
    lines += [
        "## Built with", "",
        f"**Languages:** {_names(tech.languages)}",
        f"**Frameworks:** {_names(tech.frameworks)}",
        f"**Tools:** {_names(tech.package_managers)}",
        f"**API:** {found_or_not(report.api.signals)}",
        f"**Login / users:** {found_or_not(report.authentication.signals)}",
        f"**Database:** {found_or_not(report.data.databases)}",
        "",
    ]

    if report.dependencies:
        lines += ["## Dependencies", "", "| Name | Version | Ecosystem | Kind | Declared in |", "| --- | --- | --- | --- | --- |"]
        groups = group_dependencies(report.dependencies)
        for ecosystem in sorted(groups):
            for dep in groups[ecosystem]:
                lines.append(f"| {_cell(dep.name)} | {_cell(dep.version)} | {dep.ecosystem} | {dep.kind} | `{dep.source}` |")
        lines += ["", "_Declared only. Nothing was installed and no vulnerability database was checked._", ""]

    structure = report.project_structure
    lines += ["## Project essentials", ""]
    for label, value in (
        ("Tests", structure.has_tests), ("Documentation", structure.has_docs), ("CI", structure.has_ci),
        ("Docker", structure.has_docker), ("Environment example", structure.has_environment_example),
    ):
        lines.append(f"- [{'x' if value else ' '}] {label}")
    lines.append("")

    trust = report.trust_context
    lines += ["## What we could not check", ""]
    lines += _bullets([*trust.not_verified, *trust.limitations], "_Nothing reported._")
    lines += ["", f"**Runtime:** {trust.runtime_status}", ""]
    if report.limitations.notes:
        lines += ["## Limits of this report", ""] + _bullets(report.limitations.notes) + [""]
    lines += ["---", "_Generated by Repo Inspector (read-only; code was never run)._", ""]
    return "\n".join(lines)

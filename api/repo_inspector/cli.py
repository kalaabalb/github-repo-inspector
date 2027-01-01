"""Command line interface. Everything except ``--github`` works offline.

    repo-inspector inspect                       # the current folder, short summary
    repo-inspector inspect ./my-project          # a folder
    repo-inspector inspect ./project.zip         # a ZIP archive
    repo-inspector inspect . -f markdown -o report.md
    repo-inspector inspect . -f json -o report.json
    repo-inspector render report.json            # saved JSON report -> Markdown
    repo-inspector sample                        # the bundled sample report
    repo-inspector inspect --github owner/repo   # needs internet (GITHUB_TOKEN raises limits)

Also available as ``python -m repo_inspector.cli``.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from repo_inspector import __version__
from repo_inspector.schemas.report import ProjectReport
from repo_inspector.services.local_source import LocalSourceError, snapshot_from_directory, snapshot_from_zip
from repo_inspector.services.markdown_export import health_score, render_markdown, render_terminal
from repo_inspector.services.repositories import (
    InvalidRepositoryUrlError,
    RepositoryAnalysisError,
    build_report_from_snapshot,
    validate_repository_identifiers,
)


def _emit(report: ProjectReport, fmt: str, output: str | None) -> None:
    if fmt == "markdown":
        text = render_markdown(report)
    elif fmt == "json":
        text = report.model_dump_json(indent=2) + "\n"
    else:
        text = render_terminal(report) + "\n"
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"Wrote {output}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def _inspect_github(spec: str) -> ProjectReport:
    from repo_inspector.integrations.github import GitHubClient  # imported lazily: needs network only here
    from repo_inspector.services.repositories import RepositoryService

    cleaned = spec.strip().removeprefix("https://github.com/").strip("/")
    parts = cleaned.split("/")
    if len(parts) < 2:
        raise InvalidRepositoryUrlError
    reference = validate_repository_identifiers(parts[0], parts[1])
    return asyncio.run(RepositoryService(GitHubClient()).inspect(reference))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="repo-inspector", description="Plain-English, evidence-backed reports for any codebase. Read-only; works offline.")
    parser.add_argument("--version", action="version", version=f"repo-inspector {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    inspect = sub.add_parser("inspect", help="Inspect a local folder, a ZIP file or (online) a GitHub repository.")
    inspect.add_argument("path", nargs="?", help="Folder or .zip file (default: the current folder).")
    inspect.add_argument("--github", metavar="OWNER/REPO", help="Fetch from GitHub instead (needs internet).")
    inspect.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")
    inspect.add_argument("-o", "--output", help="Write to a file instead of stdout.")
    inspect.add_argument(
        "--fail-under", type=int, metavar="SCORE",
        help="Exit with status 1 if the health score is below SCORE (0-100).",
    )

    render = sub.add_parser("render", help="Render a saved JSON report as text or Markdown (offline).")
    render.add_argument("report", help="Path to a JSON report.")
    render.add_argument("-f", "--format", choices=["text", "markdown"], default="markdown")
    render.add_argument("-o", "--output")

    sample = sub.add_parser("sample", help="Print the bundled sample report.")
    sample.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")
    sample.add_argument("-o", "--output")

    args = parser.parse_args(argv)
    if args.command == "inspect" and args.fail_under is not None and not 0 <= args.fail_under <= 100:
        inspect.error("--fail-under must be between 0 and 100")
    try:
        if args.command == "render":
            report = ProjectReport.model_validate(json.loads(Path(args.report).read_text(encoding="utf-8")))
            _emit(report, args.format, args.output)
        elif args.command == "sample":
            from repo_inspector.services.sample import load_sample_report

            _emit(load_sample_report(), args.format, args.output)
        else:
            if args.github:
                report = _inspect_github(args.github)
            else:
                target = Path(args.path or ".").expanduser()
                if target.is_dir():
                    snapshot = snapshot_from_directory(target)
                elif target.is_file() and target.suffix.lower() == ".zip":
                    snapshot = snapshot_from_zip(target.read_bytes(), name=target.name)
                else:
                    raise LocalSourceError(f"Not a folder or .zip file: {args.path}")
                report = build_report_from_snapshot(snapshot)
            _emit(report, args.format, args.output)
            if args.fail_under is not None:
                score = health_score(report.health_summary.severity_counts)
                if score < args.fail_under:
                    print(f"Health score {score} is below {args.fail_under}.", file=sys.stderr)
                    return 1
    except LocalSourceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except InvalidRepositoryUrlError:
        print("error: use OWNER/REPO or a github.com URL.", file=sys.stderr)
        return 2
    except RepositoryAnalysisError:
        print("error: the analysis failed.", file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - GitHub/network errors get a friendly message
        name = type(exc).__name__
        if name.startswith("GitHub"):
            hints = {
                "GitHubNetworkError": "cannot reach GitHub. You appear to be offline; folders and ZIPs still work without internet.",
                "GitHubRateLimitError": "GitHub rate limit reached. Set GITHUB_TOKEN to raise it.",
                "GitHubRepositoryNotFoundError": "repository not found or not public.",
            }
            print(f"error: {hints.get(name, 'GitHub returned an unexpected response.')}", file=sys.stderr)
            return 3
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

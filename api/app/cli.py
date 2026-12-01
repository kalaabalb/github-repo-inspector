"""Deprecated alias: `python -m app.cli` still works. Prefer `repo-inspector`
(or `python -m repo_inspector.cli`)."""

from repo_inspector.cli import main

if __name__ == "__main__":
    raise SystemExit(main())

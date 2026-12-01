# Repo Inspector (API and command line)

Plain-English, evidence-backed reports for any codebase: what it is, what it is built with and
what to fix first. Read-only (code is never run) and works offline for local folders and ZIPs.

```bash
pipx install "git+https://github.com/kalaabalb/github-repo-inspector.git#subdirectory=api"
repo-inspector inspect .            # short summary of the current folder
repo-inspector inspect . -f markdown -o report.md
repo-inspector inspect --github owner/repo
```

See the [project README](../README.md) for the web app, the HTTP API, limitations and design notes.

# Progress

Handoff note for the current implementation. Product and architecture decisions are in
[DECISIONS.md](DECISIONS.md); client behavior and layout guidance are in [DESIGN.md](DESIGN.md).

## Implemented

- PR #1 merged: MIT license, CONTRIBUTING guide, CI, Dockerfile, examples, and roadmap.
- Bounded GitHub repository inspection with evidence, deterministic health findings, and
  protections for repository text treated as untrusted input.
- Offline analysis of local folders and ZIP files, dependency manifest parsing, CLI inspection,
  Markdown and JSON export, plus bundled sample report endpoints.
- Flutter client with Summary, Issues, Tech, and Details tabs; plain language; share/export
  actions; local sample mode; semantic labels; and narrow-screen layout.
- Locally bundled Roboto and CanvasKit resources and a service worker cache for offline web loads.
- CI workflow with API tests, CLI smoke check, Flutter analysis, Flutter tests, and a web build.
  Latest run `44993368702` passed both `api-tests` and `client-tests` after the implementation push.
- Real browser screenshots in `docs/images/`; the Summary image is included near the top of
  `README.md`.

## Verified locally

- API: `PYTHONPATH=api python -m pytest` — 117 passed.
- Client: `flutter analyze` — no issues; `flutter test` — 29 passed.
- Release web build: `flutter build web --release --no-web-resources-cdn` succeeded.
- CLI: local folder Markdown export and bundled sample JSON smoke checks succeeded.
- Browser: live inspection of `kalaabalb/github-repo-inspector` returned HTTP 200 and rendered
  its report; “Inspect another repository” returned to the start form.
- Browser offline check: service worker activated and cached the app shell; reload with network
  emulation offline still served the app, and the bundled sample report opened.
- Browser layout checked at 1280×800 and 400×800; no narrow-screen overflow observed.

## Remaining

- ZIP/folder picking in the Flutter UI and loading saved report files are future client work.
- A hosted public demo still needs an owner-provided hosting account/domain and GitHub token.

## Since the client verification (needs a fresh verification pass)
- Python package renamed `app` -> `repo_inspector`; `api/pyproject.toml` adds the `repo-inspector`
  command (`pipx install "git+https://github.com/kalaabalb/github-repo-inspector.git#subdirectory=api"`).
  CLI: `repo-inspector inspect [folder|zip]` prints a short terminal summary (`-f markdown|json`).
- `services/plain_language.py` mirrors the Dart plain-language layer; Markdown export mirrors the client's.
- Generated platform folders (android/ios/macos/...) no longer trigger deep-path/TODO findings.
- `GITHUB_TOKEN` support (only sent to api.github.com); `docs/deployment.md` for the live demo.
- Dockerfile runs as non-root with a healthcheck.
- API tests: 126 passing. CI (api-tests and client-tests, including Flutter analyze/test) is green on
  `e57b4da`: https://github.com/kalaabalb/github-repo-inspector/actions/runs/46558010807
- The public install works: `pip install "git+https://github.com/kalaabalb/github-repo-inspector.git#subdirectory=api"`
  then `repo-inspector --version` / `repo-inspector sample`.
- `python -m app.cli` is kept as a tiny alias of `repo_inspector.cli` only because the CI workflow
  still calls it. Switch the workflow to `python -m repo_inspector.cli` (needs a token with the
  Workflows permission), add the package-install step, then delete `api/app/`.
- Release v0.1.0 published (pre-release). Issues #2, #4, #5 closed; #3 and #6 partly done and open;
  #7-#12 are new good-first-issues.
- NOT verified yet: Docker build/run of the new Dockerfile, new screenshots (the README images show
  the previous build of the UI, which is visually the same except small wording).

## Next (in order of impact)
1. Live demo deployment (see `deployment.md`; needs a hosting account and `GITHUB_TOKEN`).
2. Client: pick a ZIP/folder and analyse it through the local API; save/open reports as files
   (needs a file picker package or browser API).
3. Maven/Gradle dependency parsing; more languages and ecosystems; GitLab support.
4. Publish a GitHub release (v0.1.0) and add the PyPI/pipx install to the README once published.

## Needs the owner
- Hosting account / domain for the public demo; `GITHUB_TOKEN` for it.
- Confirm the license holder name.


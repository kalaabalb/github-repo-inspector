import dataclasses
import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repo_inspector.api import repositories as repositories_module
from repo_inspector.cli import main as cli_main
from repo_inspector.core.config import settings
from repo_inspector.main import app
from repo_inspector.services.local_source import LocalSourceError, snapshot_from_directory, snapshot_from_zip
from repo_inspector.services.markdown_export import health_score, render_markdown
from repo_inspector.services.repositories import build_report_from_snapshot

client = TestClient(app)

PROJECT = {
    "README.md": "# Demo\nA FastAPI service.\n",
    "api/requirements.txt": "fastapi>=0.110\npytest==8.0\n",
    "api/repo_inspector/main.py": "from fastapi import FastAPI\napp = FastAPI()\n\n@app.get('/health')\ndef health():\n    return {}\n",
    "tests/test_main.py": "def test_ok():\n    assert True\n",
}


def make_zip(files: dict[str, str], prefix: str = "") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, text in files.items():
            archive.writestr(prefix + path, text)
    return buffer.getvalue()


def write_project(root: Path, files: dict[str, str]) -> None:
    for path, text in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


# --- folder + ZIP analysis -----------------------------------------------------

def test_folder_analysis_runs_offline_and_matches_zip(tmp_path) -> None:
    write_project(tmp_path / "demo", PROJECT)
    folder_report = build_report_from_snapshot(snapshot_from_directory(tmp_path / "demo"))
    zip_report = build_report_from_snapshot(snapshot_from_zip(make_zip(PROJECT, "demo-main/"), "demo.zip"))

    assert folder_report.repository.source == "local"
    assert folder_report.repository.full_name == "local/demo"
    assert [s.name for s in folder_report.technologies.frameworks] == ["FastAPI"]
    assert {d.name for d in folder_report.dependencies} == {"fastapi", "pytest"}
    # The wrapper folder GitHub adds to archives is stripped.
    assert zip_report.repository.full_name == "local/demo"
    assert [s.name for s in zip_report.technologies.frameworks] == ["FastAPI"]
    assert zip_report.source_inspection.files_inspected == folder_report.source_inspection.files_inspected


def test_folder_skips_noise_and_symlinks(tmp_path) -> None:
    root = tmp_path / "p"
    write_project(root, {**PROJECT, "node_modules/x/index.js": "x", ".git/config": "x"})
    outside = tmp_path / "secret.txt"
    outside.write_text("TOP SECRET", encoding="utf-8")
    try:
        (root / "link.txt").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks unavailable")
    snapshot = snapshot_from_directory(root)

    assert not any(p.startswith(("node_modules", ".git")) for p in snapshot.files)
    assert "link.txt" not in snapshot.files
    assert "TOP SECRET" not in json.dumps(snapshot.model_dump())


def test_zip_rejects_traversal_symlinks_encrypted_and_garbage() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../evil.py", "x")
        archive.writestr("/abs.py", "x")
        archive.writestr("C:/win.py", "x")
        archive.writestr("ok/main.py", "print(1)")
        link = zipfile.ZipInfo("ok/link.py")
        link.external_attr = (0o120777 << 16)
        archive.writestr(link, "/etc/passwd")
    snapshot = snapshot_from_zip(buffer.getvalue(), "t.zip")

    assert snapshot.files == ["main.py"] or snapshot.files == ["ok/main.py"]
    with pytest.raises(LocalSourceError):
        snapshot_from_zip(b"definitely not a zip", "x.zip")


def test_zip_size_and_entry_limits(monkeypatch) -> None:
    from repo_inspector.services import local_source

    monkeypatch.setattr(local_source, "settings", dataclasses.replace(settings, local_max_archive_bytes=100))
    with pytest.raises(LocalSourceError):
        snapshot_from_zip(make_zip(PROJECT))
    monkeypatch.setattr(local_source, "settings", dataclasses.replace(settings, local_max_archive_entries=2))
    with pytest.raises(LocalSourceError):
        snapshot_from_zip(make_zip(PROJECT))


def test_large_and_binary_files_are_skipped_not_fatal(tmp_path) -> None:
    root = tmp_path / "p"
    write_project(root, PROJECT)
    (root / "api/repo_inspector/blob.py").write_bytes(b"\xff\xfe\x00\x00 not utf8")
    (root / "api/repo_inspector/big.py").write_text("x = 1\n" * 10_000, encoding="utf-8")
    report = build_report_from_snapshot(snapshot_from_directory(root))

    assert report.source_inspection.files_inspected >= 1
    assert any("big.py" in n or "blob.py" in n for n in report.limitations.notes + report.source_inspection.notes)


# --- API: archive + sample --------------------------------------------------------

def test_inspect_archive_endpoint_returns_a_report() -> None:
    response = client.post(
        "/api/v1/repositories/inspect-archive?name=demo.zip",
        content=make_zip(PROJECT, "demo/"),
        headers={"Content-Type": "application/zip"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["repository"]["source"] == "local"
    assert body["technologies"]["frameworks"][0]["name"] == "FastAPI"


def test_inspect_archive_rejects_bad_and_oversized_uploads(monkeypatch) -> None:
    assert client.post("/api/v1/repositories/inspect-archive", content=b"nope").status_code == 422
    monkeypatch.setattr(repositories_module, "settings", dataclasses.replace(settings, local_max_archive_bytes=50))
    assert client.post("/api/v1/repositories/inspect-archive", content=make_zip(PROJECT)).status_code == 413


def test_sample_report_endpoint_serves_a_valid_bundled_report() -> None:
    response = client.get("/api/v1/sample-report")
    assert response.status_code == 200
    assert response.json()["repository"]["full_name"]


def test_docs_sample_matches_bundled_sample() -> None:
    bundled = Path("api/repo_inspector/data/sample_report.json").read_text(encoding="utf-8")
    assert Path("docs/sample-report.json").read_text(encoding="utf-8") == bundled
    assert Path("client/assets/sample_report.json").read_text(encoding="utf-8") == bundled


# --- Markdown + CLI ------------------------------------------------------------------

def test_markdown_export_is_complete_and_deterministic(tmp_path) -> None:
    write_project(tmp_path / "demo", PROJECT)
    report = build_report_from_snapshot(snapshot_from_directory(tmp_path / "demo"))
    text = render_markdown(report)

    assert render_markdown(report) == text
    for heading in ("# Repository report: local/demo", "## Summary", "## Issues", "## Built with",
                    "## Dependencies", "## What we could not check"):
        assert heading in text
    assert "| fastapi | >=0.110 | PyPI | runtime |" in text
    assert "local analysis" in text and "Stars / forks" not in text


def test_health_score_matches_client_formula() -> None:
    assert health_score({"high": 1}) == 82
    assert health_score({"high": 20}) == 0
    assert health_score({}) == 100


def test_cli_inspect_render_and_sample(tmp_path, capsys) -> None:
    write_project(tmp_path / "demo", PROJECT)
    out_json = tmp_path / "r.json"
    assert cli_main(["inspect", str(tmp_path / "demo"), "-f", "json", "-o", str(out_json)]) == 0
    assert json.loads(out_json.read_text())["repository"]["source"] == "local"

    assert cli_main(["render", str(out_json)]) == 0
    assert "# Repository report: local/demo" in capsys.readouterr().out

    zip_path = tmp_path / "demo.zip"
    zip_path.write_bytes(make_zip(PROJECT))
    assert cli_main(["inspect", str(zip_path)]) == 0
    assert "FastAPI" in capsys.readouterr().out

    assert cli_main(["sample"]) == 0
    assert cli_main(["inspect", str(tmp_path / "missing")]) == 2


# --- plain language (kept in step with the Dart client) ---------------------------

def test_plain_language_matches_the_client_wording() -> None:
    from repo_inspector.services.plain_language import (
        health_score, join_natural, priority_label, score_sentence, score_verdict,
    )

    assert health_score({"high": 1}) == 82
    assert health_score({"high": 1, "medium": 1, "info": 3}) == 74
    assert health_score({"high": 20}) == 0
    assert [score_verdict(s) for s in (95, 70, 50, 10)] == [
        "Looks healthy", "A few things to fix", "Needs attention", "Needs work",
    ]
    assert score_sentence({"high": 1}) == "1 thing to look at: 1 to fix now."
    assert score_sentence({"high": 1, "medium": 1}) == "2 things to look at: 1 to fix now, 1 worth fixing."
    assert score_sentence({}) == "No problems were found in the files we looked at."
    assert join_natural(["a", "b", "c"]) == "a, b and c"
    assert join_natural(["a", "b", "c", "d", "e"]) == "a, b, c, d and 1 more"
    assert [priority_label(s) for s in ("high", "medium", "low", "info")] == [
        "Fix now", "Worth fixing", "Minor", "Good to know",
    ]


def test_describe_project_keeps_proper_nouns(tmp_path) -> None:
    from repo_inspector.services.plain_language import describe_project

    write_project(tmp_path / "demo", PROJECT)
    report = build_report_from_snapshot(snapshot_from_directory(tmp_path / "demo"))
    text = describe_project(report)
    assert text.endswith("using FastAPI.")
    assert "written in Python" in text


def test_terminal_summary_is_short_and_readable(tmp_path) -> None:
    from repo_inspector.services.markdown_export import render_terminal

    write_project(tmp_path / "demo", PROJECT)
    report = build_report_from_snapshot(snapshot_from_directory(tmp_path / "demo"))
    text = render_terminal(report)
    assert "Health" in text and "/100" in text and "Built with" in text
    assert len(text.splitlines()) < 30


def test_cli_defaults_to_the_current_folder_and_prints_a_summary(tmp_path, capsys, monkeypatch) -> None:
    write_project(tmp_path / "demo", PROJECT)
    monkeypatch.chdir(tmp_path / "demo")
    assert cli_main(["inspect"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("local/demo") and "Health" in out


@pytest.mark.parametrize("fmt", ["text", "markdown", "json"])
def test_cli_fail_under_keeps_report_and_accepts_exact_score(tmp_path, capsys, fmt) -> None:
    root = tmp_path / "demo"
    write_project(root, {"main.py": "print('hello')\n"})
    report = build_report_from_snapshot(snapshot_from_directory(root))
    score = health_score(report.health_summary.severity_counts)
    assert score < 100
    args = ["inspect", str(root), "--format", fmt, "--fail-under"]

    assert cli_main([*args, str(score + 1)]) == 1
    captured = capsys.readouterr()
    assert f"Health score {score} is below {score + 1}" in captured.err
    if fmt == "json":
        assert json.loads(captured.out)["repository"]["full_name"] == "local/demo"
    else:
        assert "local/demo" in captured.out

    assert cli_main([*args, str(score)]) == 0
    assert capsys.readouterr().err == ""
    assert cli_main([*args, "0"]) == 0


def test_cli_fail_under_writes_report_even_when_below_threshold(tmp_path, capsys) -> None:
    archive = tmp_path / "demo.zip"
    archive.write_bytes(make_zip({"main.py": "print('hello')\n"}))
    output = tmp_path / "report.json"
    assert cli_main(["inspect", str(archive), "-f", "json", "-o", str(output), "--fail-under", "100"]) == 1
    assert json.loads(output.read_text(encoding="utf-8"))["repository"]["source"] == "local"
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("score", ["-1", "101", "abc"])
def test_cli_fail_under_rejects_invalid_scores(score) -> None:
    with pytest.raises(SystemExit) as exc:
        cli_main(["inspect", "--fail-under", score])
    assert exc.value.code == 2


def test_cli_version(capsys) -> None:
    import pytest as _pytest

    with _pytest.raises(SystemExit) as exit_info:
        cli_main(["--version"])
    assert exit_info.value.code == 0
    assert "repo-inspector" in capsys.readouterr().out


def test_build_output_folders_are_ignored(tmp_path) -> None:
    root = tmp_path / "p"
    write_project(root, {**PROJECT, "build/lib/x.py": "import fastapi", "dist/y.py": "x = 1"})
    snapshot = snapshot_from_directory(root)
    assert not any(p.startswith(("build/", "dist/")) for p in snapshot.files)


def test_old_module_path_still_works_as_an_alias() -> None:
    from app.cli import main as old_main

    assert old_main is cli_main

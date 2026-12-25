"""Release selection must be independent of the contents of a user's home."""

from pathlib import Path

import pytest

from release import ROOT, sources


def test_public_inputs_include_the_installer_and_tests() -> None:
    files = set(sources(ROOT))
    required = {
        "install.sh",
        "uninstall.sh",
        "integrations/desktop_setup.py",
        "release.py",
        "release-files.txt",
        "LICENSE",
        "services/tamil.lrc",
        "cache/__init__.py",
        "config/defaults.yaml",
        "tests/preview-headless.sh",
    }
    assert {Path(name) for name in required} <= files
    assert all(p.relative_to(ROOT) in files for p in (ROOT / "tests").glob("test_*.py"))
    assert not any(p.name == "HANDOFF.md" or p.suffix == ".log" for p in files)


@pytest.mark.parametrize(
    "entry", ["HANDOFF.md", "../notes", "absolute", "link", "missing", "build/a"]
)
def test_bad_release_entries_fail_closed(tmp_path: Path, entry: str) -> None:
    private = tmp_path / "HANDOFF.md"
    private.write_text("local")
    (tmp_path / "link").symlink_to(private)
    (tmp_path / "release-files.txt").write_text(str(private) if entry == "absolute" else entry)
    with pytest.raises(ValueError):
        sources(tmp_path)


@pytest.mark.parametrize(
    "entry",
    [
        "config/.env.local",
        "app.log",
        ".coverage.worker",
        ".pytest_cache/README.md",
        "project.egg-info/PKG-INFO",
        "cache/snapshot.tmp",
        "build/preview.png",
    ],
)
def test_existing_private_files_cannot_be_listed(tmp_path: Path, entry: str) -> None:
    private = tmp_path / entry
    private.parent.mkdir(parents=True, exist_ok=True)
    private.write_text("local")
    (tmp_path / "release-files.txt").write_text(entry)
    with pytest.raises(ValueError):
        sources(tmp_path)


def test_unlisted_local_content_is_ignored(tmp_path: Path) -> None:
    (tmp_path / "release-files.txt").write_text("README.md\n")
    (tmp_path / "README.md").write_text("hello")
    (tmp_path / "personal.lrc").write_text("private")
    assert sources(tmp_path) == [Path("README.md")]

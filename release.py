"""Build local distribution artifacts from the reviewed source list. Never publishes."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
SOURCE = "music-aesthetic-source.zip"
PRIVATE = {
    "HANDOFF.md", ".env", ".git", ".venv", "__pycache__", "build", "dist", "logs",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea", ".vscode", "htmlcov",
}


def _private(relative: Path) -> bool:
    return any(
        part in PRIVATE
        or part.startswith((".env.", ".coverage"))
        or part.endswith((".egg-info", ".log", ".tmp", ".pyc", ".pyo"))
        for part in relative.parts
    )


def sources(root: Path) -> list[Path]:
    entries = (root / "release-files.txt").read_text().splitlines()
    files: list[Path] = []
    for entry in entries:
        relative = Path(entry)
        path = root / relative
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or _private(relative)
            or path.resolve() != path
            or not path.is_file()
            or relative in files
        ):
            raise ValueError(f"Invalid, missing or duplicate release entry: {entry}")
        files.append(relative)
    return sorted(files)


def build(root: Path, output: Path) -> None:
    """Stage once so the source archive and wheel use the same reviewed inputs."""
    files = sources(root)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as directory:
        staging = Path(directory)
        tree = staging / "music-aesthetic"
        archive = staging / SOURCE
        with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
            for relative in files:
                path = tree / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / relative, path)
                bundle.write(path, path.relative_to(staging))
        if shutil.which("uv"):
            cmd = ["uv", "build", "--wheel", "--out-dir", str(staging)]
        else:
            cmd = [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--no-deps",
                "--wheel-dir",
                str(staging),
                ".",
            ]
        subprocess.run(cmd, cwd=tree, check=True)
        (wheel,) = staging.glob("music_aesthetic-*.whl")
        with ZipFile(wheel) as built:
            (metadata,) = [
                name for name in built.namelist() if name.endswith(".dist-info/METADATA")
            ]
            headers = built.read(metadata).decode()
            version = wheel.name.split("-")[1]
            if (
                f"Version: {version}\n" not in headers
                or f"%(prog)s {version}" not in built.read("main.py").decode()
            ):
                raise ValueError("The package and CLI versions disagree")
            dependencies = {
                line.split(": ", 1)[1]
                for line in headers.split("\n\n", 1)[0].splitlines()
                if line.startswith("Requires-Dist: ") and "extra ==" not in line
            }

            def normalize(item: str) -> tuple[str, ...]:
                name = re.split("[<>=!~]", item, maxsplit=1)[0]
                return (name.lower(), *sorted(item[len(name) :].split(",")))

            expected = (tree / "requirements.txt").read_text().splitlines()
            if set(map(normalize, dependencies)) != set(map(normalize, expected)):
                raise ValueError("requirements.txt differs from the packaged runtime dependencies")
        sums = staging / "SHA256SUMS"
        sums.write_text(
            "".join(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                for path in (wheel, archive)
            )
        )
        for artifact in (wheel, archive, sums):
            artifact.replace(output / artifact.name)
            print(output / artifact.name)
        print(f"Included {len(files)} source files")


if __name__ == "__main__":
    build(ROOT, ROOT / "dist")

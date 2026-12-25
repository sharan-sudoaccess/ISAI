from pathlib import Path

import pytest

from config.loader import ConfigLoader
from main import main
from utils.errors import ConfigError


@pytest.mark.parametrize(
    "content",
    [
        "app: {fps: bad}",
        "providers: {order: [typo]}",
        "artwork: {show: 1}",
        "theme: {accent: invalid}",
        "app: {typo: 1}",
    ],
)
def test_invalid_config(tmp_path: Path, content: str) -> None:
    user = tmp_path / "user.yaml"
    user.write_text(content)
    with pytest.raises(ConfigError):
        ConfigLoader(Path("config"), user).load()


def test_invalid_cli_fps(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("main.CACHE_DIR", tmp_path)
    assert main(["--check", "--fps", "0"]) == 1

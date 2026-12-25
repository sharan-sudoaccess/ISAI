from pathlib import Path

import pytest

from integrations.desktop_setup import waybar_config

MODULE = Path("integrations/waybar.json").read_text()


def test_insert_in_upper_bar_only() -> None:
    bottom = '{"position":"bottom","modules-right":["clock",],}'
    config = (
        "["
        + bottom
        + """,
    { // top bar
      "position":"top",
      /* Keep this comment */
      "modules-right": [ "tray", "network", ],
    },],"""
    )
    result = waybar_config(config, MODULE)
    assert result.startswith("[" + bottom)
    assert "/* Keep this comment */" in result
    assert '"custom/music-aesthetic", "tray", "network"' in result
    with pytest.raises(ValueError):
        waybar_config(result, MODULE)


def test_missing_list_does_not_modify_another_bar() -> None:
    with pytest.raises(ValueError):
        waybar_config('[{"position":"top"},{"position":"bottom","modules-right":[]}]', MODULE)

"""Decode keyboard and SGR mouse events, including split terminal reads."""

import re

_MOUSE = re.compile(r"\x1b\[<(\d{1,4});(\d{1,6});(\d{1,6})([Mm])")
_CSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|O[A-Z])")
_NAV = {
    "A": "up",
    "B": "down",
    "C": "right",
    "D": "left",
    "H": "home",
    "Z": "backtab",
    "F": "end",
    "1~": "home",
    "4~": "end",
    "5~": "pageup",
    "6~": "pagedown",
    "7~": "home",
    "8~": "end",
}


class InputDecoder:
    def __init__(self) -> None:
        self._pending = ""
        self._since = 0.0

    def feed(self, data: str, now: float, *, arrows: bool = False) -> list[str | tuple[int, int]]:
        text = self._pending + data
        if not self._pending:
            self._since = now
        self._pending = ""
        events: list[str | tuple[int, int]] = []
        while text:
            if text[0] != "\x1b":
                events.append(text[0])
                text = text[1:]
                continue
            mouse = _MOUSE.match(text)
            if mouse:
                button, x, y, action = mouse.groups()
                if button == "0" and action == "M":
                    events.append((int(x) - 1, int(y) - 1))
                elif arrows and action == "M" and button in ("64", "65"):
                    events.append("up" if button == "64" else "down")
                text = text[mouse.end() :]
                continue
            sequence = _CSI.match(text)
            if sequence:
                # Keep navigation separate from printable search letters.
                if arrows and sequence[0][2:] in _NAV:
                    events.append(_NAV[sequence[0][2:]])
                text = text[sequence.end() :]
                continue
            if text in ("\x1b", "\x1bO") or text.startswith("\x1b["):
                if now - self._since < 0.08 and len(text) < 48:
                    self._pending = text
                elif text == "\x1b":
                    events.append(text)
                break
            text = text[2:]
        return events

"""Interface messages. English source strings are the fallback, never lookup user content."""

from dataclasses import dataclass

from config.tamil_ui import TAMIL
from utils.text import display_width

INTERFACES = {"en": "English", "ta": "தமிழ்"}
CATALOGS = {"en": {}, "ta": TAMIL}


@dataclass(frozen=True, slots=True)
class Interface:
    code: str = "en"

    def __call__(self, message: str) -> str:
        return CATALOGS[self.code].get(message, message)

    def footer(self, action: str, back: str, span: int) -> tuple[str, str]:
        """Choose full or compact labels using the translated terminal widths."""
        accept = self(f"Enter {action}") if action else ""
        cancel = self(f"Esc {back}")
        if display_width(accept) + display_width(cancel) + 3 <= span:
            return accept, cancel
        compact = self(f"↵ {action}") if action else ""
        if compact and display_width(compact) + 4 > span:
            compact = "↵"
        return compact, "Esc"

    def cycle(self, step: int = 1) -> "Interface":
        names = tuple(INTERFACES)
        return Interface(names[(names.index(self.code) + step) % len(names)])

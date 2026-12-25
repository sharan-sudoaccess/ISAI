"""Search the language registry without changing the current lyric source."""

from wcwidth import iter_graphemes

from config.interface import CATALOGS
from config.languages import LANGUAGES

# These are search aliases. Adding a preset never requires an alias.
_ALIASES = {
    "original": "automatic",
    "tamil": "தமிழ்",
    "hindi": "हिन्दी हिंदी",
    "telugu": "తెలుగు",
    "malayalam": "മലയാളം",
    "kannada": "ಕನ್ನಡ",
    "japanese": "日本語",
    "korean": "한국어",
    "chinese": "simplified chinese 简体中文 zh-hans",
    "traditional": "traditional chinese 繁體中文 zh-hant",
    "spanish": "español",
    "french": "français",
    "german": "deutsch",
    "portuguese": "português",
    "italian": "italiano",
    "russian": "русский",
    "arabic": "العربية",
    "bengali": "বাংলা bangla",
    "punjabi": "ਪੰਜਾਬੀ gurmukhi",
    "marathi": "मराठी",
    "urdu": "اردو",
    "indonesian": "bahasa indonesia",
    "thai": "ไทย",
    "vietnamese": "tiếng việt",
    "turkish": "türkçe",
    "persian": "فارسی farsi",
}
_ORDER = (
    "original",
    *sorted((key for key in LANGUAGES if key != "original"), key=lambda k: LANGUAGES[k].name),
)


def _matches(query: str) -> tuple[str, ...]:
    term = query.casefold().strip().replace("_", "-")
    if not term:
        return _ORDER
    ranked = []
    for key in _ORDER:
        info = LANGUAGES[key]
        names = (
            info.name.casefold(),
            info.tag.casefold(),
            key,
            _ALIASES.get(key, "").casefold(),
            *(table[info.name].casefold() for table in CATALOGS.values() if info.name in table),
        )
        if term == info.tag.casefold():
            return (key,)
        if term in names:
            rank = 0
        elif any(name.startswith(term) for name in names):
            rank = 1
        elif any(term in name for name in names):
            rank = 2
        else:
            continue
        ranked.append((rank, key))
    return tuple(key for _, key in sorted(ranked, key=lambda item: item[0]))


class LanguagePicker:
    def __init__(
        self, current: str, favorites: tuple[str, ...] = (), *, direct: bool = False
    ) -> None:
        self.direct = direct
        self.current = current
        self.query = ""
        self.favorites = favorites
        self.results = self._ordered()
        self.index = self.results.index(current)
        self.page = 8
        self.column_size = 0

    def _ordered(self) -> tuple[str, ...]:
        if self.query.strip():
            return _matches(self.query)
        return tuple(dict.fromkeys(("original", *self.favorites, *_ORDER)))

    @property
    def focused(self) -> str | None:
        return self.results[self.index] if self.results else None

    def window(self, width: int, height: int) -> list[tuple[int, int, str]]:
        """Lay out alphabetic columns and keep the cursor visible on resize."""
        count = len(self.results)
        self.page = max(1, height)
        self.column_size = (count + 1) // 2 if width >= 46 and count > self.page else 0
        rows = self.column_size or count or 1
        start = max(0, min(self.index % rows - self.page // 2, rows - self.page))
        return [
            (i // rows, i % rows - start, key)
            for i, key in enumerate(self.results)
            if start <= i % rows < start + self.page
        ]

    def handle(self, key: str) -> str | None:
        """Return a choice only on explicit confirmation."""
        if key in ("\r", "\n"):
            return self.focused
        if key.startswith("pick:"):
            return key[5:] if key[5:] in self.results else None
        if key == "*" or key.startswith("pin:"):
            focus = self.focused
            target = key[4:] if key.startswith("pin:") else focus
            if focus and target and target != "original" and target in self.results:
                if target in self.favorites:
                    self.favorites = tuple(name for name in self.favorites if name != target)
                else:
                    self.favorites += (target,)
                self.results = self._ordered()
                self.index = self.results.index(focus)
            return None
        query = self.query
        if key in ("\x7f", "\b"):
            query = "".join(list(iter_graphemes(query))[:-1])
        elif key == "\x15":
            query = ""
        elif len(key) == 1 and key.isprintable() and len(query) < 48:
            query += key
        if query != self.query:
            self.query = query
            self.results = self._ordered()
            self.index = 0 if query.strip() else self.results.index(self.current)
            return None
        count = len(self.results)
        if count:
            if key in ("up", "down", "\t", "backtab"):
                self.index = (self.index + (-1 if key in ("up", "backtab") else 1)) % count
            elif self.column_size and key in ("left", "right"):
                row = self.index % self.column_size
                offset = self.column_size if key == "right" else 0
                self.index = min(count - 1, row + offset)
            elif key in ("left", "right", "pageup", "pagedown"):
                step = 1 if key in ("left", "right") else self.page
                delta = -step if key in ("left", "pageup") else step
                self.index = min(count - 1, max(0, self.index + delta))
            elif key in ("home", "end"):
                self.index = 0 if key == "home" else count - 1
        return None

"""One registry for font selection, diagnostics, preview captions and search hints."""

import re
from dataclasses import dataclass

from utils.text import char_width


@dataclass(frozen=True, slots=True)
class Language:
    name: str
    tag: str
    font: str
    sample: str
    script: str


_LATIN = r"[a-zA-ZÀ-ÖØ-öø-ɏḀ-ỿ]"
_ARABIC = r"[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff]"
_DEVANAGARI = r"[\u0900-\u097f]"

LANGUAGES = {
    "original": Language("Auto", "und", "", "Hello · வணக்கம் · 世界", ""),
    "english": Language("English", "en", "", "Good morning, everyone", _LATIN),
    "tamil": Language("Tamil", "ta", "Tamil", "அனைவருக்கும் காலை வணக்கம்", r"[\u0b80-\u0bff]"),
    "hindi": Language("Hindi", "hi", "Devanagari", "सभी को सुप्रभात", _DEVANAGARI),
    "telugu": Language("Telugu", "te", "Telugu", "అందరికీ శుభోదయం", r"[\u0c00-\u0c7f]"),
    "malayalam": Language("Malayalam", "ml", "Malayalam", "എല്ലാവർക്കും സുപ്രഭാതം", r"[\u0d00-\u0d7f]"),
    "kannada": Language("Kannada", "kn", "Kannada", "ಎಲ್ಲರಿಗೂ ಶುಭೋದಯ", r"[\u0c80-\u0cff]"),
    "japanese": Language("Japanese", "ja", "CJK JP", "皆さん、おはようございます", r"[ぁ-ヿｦ-ﾟ]"),
    "korean": Language("Korean", "ko", "CJK KR", "여러분, 좋은 아침입니다", r"[가-힣ᄀ-ᇿㄱ-ㆎ]"),
    "chinese": Language("Chinese (SC)", "zh-CN", "CJK SC", "早上好，欢迎来到这里", r"[㐀-鿿]"),
    "traditional": Language("Chinese (TC)", "zh-TW", "CJK TC", "早安，歡迎來到這裡", r"[㐀-鿿]"),
    "spanish": Language("Spanish", "es", "", "Buenos días a todos", _LATIN),
    "french": Language("French", "fr", "", "Bonjour à tous", _LATIN),
    "german": Language("German", "de", "", "Guten Morgen zusammen", _LATIN),
    "portuguese": Language("Portuguese", "pt", "", "Bom dia a todos", _LATIN),
    "italian": Language("Italian", "it", "", "Buongiorno a tutti", _LATIN),
    "russian": Language("Russian", "ru", "", "Всем доброе утро", r"[\u0400-\u052f]"),
    "arabic": Language("Arabic", "ar", "Arabic", "صباح الخير للجميع", _ARABIC),
    "bengali": Language("Bengali", "bn", "Bengali", "সবাইকে সুপ্রভাত", r"[\u0980-\u09ff]"),
    "punjabi": Language("Punjabi", "pa", "Gurmukhi", "ਸਭ ਨੂੰ ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ", r"[\u0a00-\u0a7f]"),
    "marathi": Language("Marathi", "mr", "Devanagari", "सर्वांना शुभ प्रभात", _DEVANAGARI),
    "urdu": Language("Urdu", "ur", "Arabic", "سب کو صبح بخیر", _ARABIC),
    "indonesian": Language("Indonesian", "id", "", "Selamat pagi semuanya", _LATIN),
    "thai": Language("Thai", "th", "Thai", "สวัสดีตอนเช้าทุกคน", r"[\u0e00-\u0e7f]"),
    "vietnamese": Language("Vietnamese", "vi", "", "Chào buổi sáng mọi người", _LATIN),
    "turkish": Language("Turkish", "tr", "", "Herkese günaydın", _LATIN),
    "persian": Language("Persian", "fa", "Arabic", "صبح همگی بخیر", _ARABIC),
}
CJK = ("japanese", "korean", "chinese", "traditional")
# Han characters overlap. Use a locale hint first, then distinctive spellings.
_TRADITIONAL = "體歡這裡學國來語愛聽音樂風見時萬與為臺灣門頭會說開長書東車過雲"
_SIMPLIFIED = "体欢这里学国来语爱听音乐风见时万与为台湾门头会说开长书东车过云"


_TAGS = {info.tag.lower(): key for key, info in LANGUAGES.items()}
_TAGS.update({"zh-hant": "traditional", "zh-hk": "traditional", "zh-hans": "chinese"})


def language_from_tag(tag: str) -> str:
    """Resolve an LRC locale to a preset without changing the user's preference."""
    key = tag.strip().lower().replace("_", "-")
    if key in LANGUAGES:
        return key
    while key:
        if key in _TAGS:
            return _TAGS[key]
        key = key.rpartition("-")[0]
    return "original"


def needs_shaping(text: str) -> bool:
    """Shape Unicode letters and combining sequences even without a preset."""
    return not text.isascii() and any(
        not ch.isascii() and (ch.isalnum() or char_width(ch) == 0) for ch in text
    )


def detect(text: str, preference: str = "original") -> str:
    """Choose a font and locale hint. Pango determines scripts within the line."""
    for name in ("japanese", "korean"):
        if re.search(LANGUAGES[name].script, text):
            return name
    if re.search(LANGUAGES["chinese"].script, text):
        if preference in CJK:
            return preference
        return (
            "traditional"
            if any(c in text for c in _TRADITIONAL if c not in _SIMPLIFIED)
            else "chinese"
        )
    hint = LANGUAGES[preference]
    for name, info in LANGUAGES.items():
        if (
            info.script
            and info.script != _LATIN
            and name not in CJK
            and re.search(info.script, text)
        ):
            return preference if hint.script == info.script else name
    if re.search(_LATIN, text):
        return preference if hint.script == _LATIN else "english"
    return "original"


def language_bonus(raw: str, preference: str) -> int:
    """Only score caption content. Latin metadata tags must not bias results."""
    if preference == "original" or not raw:
        return 0
    info = LANGUAGES[preference]
    tagged = re.search(r"\[(?:lang|language):\s*([a-zA-Z_-]+)\s*\]", raw, re.I)
    if tagged:
        preset = language_from_tag(tagged[1])
        if preset != "original":
            return 6 if preset == preference else 0
    text = re.sub(r"\[[^\]\n]*\]|<[\d:.]+>", "", raw)
    if preference in ("chinese", "traditional"):
        if not re.search(LANGUAGES["chinese"].script, text) or detect(text) in (
            "japanese",
            "korean",
        ):
            return 0
        if any(ch in text for ch in set(_TRADITIONAL) ^ set(_SIMPLIFIED)):
            return 6 if detect(text) == preference else 1
        return 3
    if not re.search(info.script, text):
        return 0
    # A shared script is weak evidence, especially for Latin text.
    return 2 if info.script in (_LATIN, _ARABIC, _DEVANAGARI) else 6

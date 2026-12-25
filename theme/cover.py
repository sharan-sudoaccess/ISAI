"""Choose a bright accent once per cover, away from the render thread."""

from PIL import Image

from theme.colors import blend


def cover_accent(image: Image.Image) -> str | None:
    """Weight chromatic midtones by area. Neutral covers keep the theme accent."""
    sample = image.resize((48, 48)).quantize(colors=12).convert("RGB")
    best = 0.0
    accent = None
    for count, color in sample.getcolors() or []:
        if not isinstance(color, tuple):
            continue
        r, g, b = color
        chroma = max(color) - min(color)
        light = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
        if chroma < 30 or light < 0.10:
            continue
        weight = count**0.5 * chroma * (1 - abs(0.60 - light))
        if weight > best:
            best = weight
            # Lift dark colors for text on the shaded backdrop.
            tint = max(0.14, (0.72 - light) / (1 - light))
            accent = blend(f"#{r:02x}{g:02x}{b:02x}", "#ffffff", tint)
    return accent

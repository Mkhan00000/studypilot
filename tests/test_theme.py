"""Both colour modes must be readable. WCAG asks for 4.5:1 for text and 3:1 for shapes."""

import re
import tomllib

import pytest

from studypilot import config
from ui import charts, theme

SETTINGS = tomllib.loads((config.PROJECT_ROOT / ".streamlit/config.toml").read_text(encoding="utf-8"))
SHARED, MODES = SETTINGS["theme"], ("light", "dark")


def rgb(colour: str) -> tuple[float, ...]:
    return tuple(int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))


def contrast(first, second) -> float:
    def luminance(colour):
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def mix(top, bottom, share):
    return tuple(share * a + (1 - share) * b for a, b in zip(top, bottom, strict=True))


@pytest.mark.parametrize("mode", MODES)
def test_text_is_readable(mode):
    colours = SHARED[mode]
    page, text = rgb(colours["backgroundColor"]), rgb(colours["textColor"])
    panel, sidebar = rgb(colours["secondaryBackgroundColor"]), colours["sidebar"]
    muted = int(re.search(r"--muted: .*? (\d+)%", theme.CSS)[1]) / 100
    pairs = {
        "text": (text, page),
        "text on panels": (text, panel),
        "muted text": (mix(text, page, muted), page),
        "links": (rgb(colours["linkColor"]), page),
        "primary button": ((1, 1, 1), rgb(colours["primaryColor"])),
        "sidebar": (rgb(sidebar["textColor"]), rgb(sidebar["backgroundColor"])),
        "page badge": (rgb(SHARED["yellowTextColor"]), rgb(SHARED["yellowBackgroundColor"])),
        **{f"{name} message": (rgb(colours[f"{name}TextColor"]), rgb(colours[f"{name}BackgroundColor"]))
           for name in ("green", "red", "blue")},
    }
    weak = {name: round(contrast(*pair), 2) for name, pair in pairs.items() if contrast(*pair) < 4.5}
    assert not weak


@pytest.mark.parametrize("mode", MODES)
def test_charts_are_visible(mode):
    assert contrast(rgb(charts.PETROL), rgb(SHARED[mode]["backgroundColor"])) >= 3

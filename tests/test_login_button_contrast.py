import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _normalize_hex(value):
    hex_value = value.lstrip("#").lower()
    if len(hex_value) == 3:
        hex_value = "".join(char * 2 for char in hex_value)
    assert len(hex_value) == 6, f"expected 3- or 6-digit hex color, got {value!r}"
    return f"#{hex_value}"


def _relative_luminance(hex_color):
    hex_color = _normalize_hex(hex_color)
    channels = tuple(int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))

    def linearize(channel):
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linearize(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(foreground, background):
    first = _relative_luminance(foreground)
    second = _relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def _plain_button_rule():
    text = (ROOT / "templates" / "login.html").read_text(encoding="utf-8")
    match = re.search(r"^\s*button\{([^}]*)\}", text, re.MULTILINE)
    assert match, "plain button{...} rule not found in templates/login.html"
    return match.group(1)


def test_plain_button_has_explicit_hex_color():
    rule = _plain_button_rule()
    match = re.search(r"(?:^|;)\s*color\s*:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", rule)
    assert match, f"plain button rule has no explicit hex color declaration: {rule!r}"


def test_plain_button_contrast_against_gradient_stops():
    rule = _plain_button_rule()
    color_match = re.search(r"(?:^|;)\s*color\s*:\s*(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", rule)
    assert color_match, f"plain button rule has no explicit hex color declaration: {rule!r}"
    gradient_match = re.search(r"background\s*:\s*linear-gradient\(([^)]*)\)", rule)
    assert gradient_match, f"plain button rule has no linear-gradient background: {rule!r}"
    stops = re.findall(r"(?:#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b", gradient_match.group(1))
    assert len(stops) >= 2, f"expected at least two gradient stops, got {stops!r}"
    for stop in stops:
        contrast = _contrast(color_match.group(1), stop)
        assert contrast >= 4.5, f"contrast {contrast:.2f}:1 vs {stop} is below 4.5:1"


def test_plain_button_markup_is_present():
    text = (ROOT / "templates" / "login.html").read_text(encoding="utf-8")
    assert '<button type="submit">Login with Password</button>' in text

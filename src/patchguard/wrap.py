"""Display-width aware line wrapping.

Widths follow terminal conventions: East Asian wide/fullwidth characters take
two columns, combining marks take none, and a tab expands to four columns.
"""

from __future__ import annotations

import unicodedata

TAB_WIDTH = 4
_WIDE = frozenset({"W", "F"})


def char_width(ch: str) -> int:
    """Columns occupied by a single character."""
    if ch == "\t":
        return TAB_WIDTH
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in _WIDE else 1


def display_width(text: str) -> int:
    """Columns occupied by *text* when rendered in a terminal."""
    return sum(char_width(ch) for ch in text)


def wrap(text: str, width: int = 78, break_long_words: bool = False) -> list[str]:
    """Wrap *text* to *width* columns.

    Existing newlines are preserved as hard breaks. Words longer than *width*
    are left on their own line unless *break_long_words* is true, in which case
    they are split across lines by character.
    """
    if width <= 0:
        raise ValueError("width must be positive")
    if not text:
        return []

    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
        else:
            lines.extend(_wrap_paragraph(paragraph, width, break_long_words))
    return lines


def _wrap_paragraph(paragraph: str, width: int, break_long_words: bool) -> list[str]:
    words = paragraph.split()
    if not words:
        return [""]

    lines: list[str] = []
    current = ""
    current_width = 0

    for word in words:
        word_width = display_width(word)

        if current:
            if current_width + 1 + word_width <= width:
                current = f"{current} {word}"
                current_width += 1 + word_width
                continue
            lines.append(current)
            current = ""
            current_width = 0

        if word_width <= width:
            current = word
            current_width = word_width
        elif break_long_words:
            for ch in word:
                ch_width = char_width(ch)
                if current_width + ch_width > width:
                    if current:
                        lines.append(current)
                    current = ""
                    current_width = 0
                current += ch
                current_width += ch_width
        else:
            lines.append(word)

    if current:
        lines.append(current)
    return lines

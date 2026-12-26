"""Fail when a card's pinyin letters cannot be a reading of its characters.

Usage: pip install pypinyin==0.56.0 && python3 mandarin/tools/check_pinyin_letters.py

Tones are ignored, 儿 may be written er or r, and any dictionary reading of a
character is accepted, so the documented conventions never fail. That also means a
wrong tone, or the wrong reading of a character with several (长 as zhǎng for
"long"), is not caught here: check_pinyin.py lists those for a person to judge.
"""
import pathlib
import re
import sys
import unicodedata

from pypinyin import Style, pinyin

SETS = pathlib.Path(__file__).resolve().parent.parent / "sets"
TONE_MARKS = "\u0304\u0301\u030c\u0300"  # macron, acute, caron, grave; ü keeps its dots
EXTRA_READINGS = {"嗯": {"en"}}  # textbook spelling that pypinyin lacks (it has n and ng)


def letters(text):
    """Lower-case letters only, without tone marks."""
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if c not in TONE_MARKS)
    return "".join(c for c in unicodedata.normalize("NFC", text) if c.isalpha())


def pattern(term):
    """A regex for every way to spell the term, or None if it has unknown characters."""
    spoken = term.split("｜")[-1]  # sentence-pattern cards give pinyin for the example only
    parts = []
    for char in spoken:
        if char.isdigit():  # 2 can be èr or liǎng, or stay a digit; the rest is still checked
            parts.append("[a-zü]*")
        elif char == "儿":
            parts.append("(?:er|r)")
        elif char.isascii() and char.isalpha():
            parts.append(char.lower())
        elif char.isalpha() or char == "〇":
            found = pinyin(char, style=Style.NORMAL, heteronym=True, v_to_u=True, errors="ignore")
            if not found:
                return None
            readings = {letters(r) for r in found[0]} | EXTRA_READINGS.get(char, set())
            parts.append("(?:" + "|".join(sorted(readings)) + ")")
    return "".join(parts)


def main():
    errors = checked = 0
    for path in sorted(SETS.glob("*.tsv")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            term, tab, definition = line.partition("\t")
            if not tab:
                continue  # check_sets.py reports malformed lines
            mine = definition.split(" — ")[0]
            expected = pattern(term)
            if expected is None:
                print(f"not checked: sets/{path.name}:{n}  {term}  (unknown characters)")
                continue
            checked += 1
            if not re.fullmatch(expected, letters(mine)):
                errors += 1
                print(f"ERROR sets/{path.name}:{n}  {term}  {mine!r} does not spell these characters")
    print(f"{checked} cards checked, {errors} with wrong letters")
    if not checked:
        print("ERROR no cards were checked")
    return 1 if errors or not checked else 0


if __name__ == "__main__":
    sys.exit(main())

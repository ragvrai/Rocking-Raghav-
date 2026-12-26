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
# Digits in a term may be read out (2 as èr or liǎng, 10:15 as shí diǎn yí kè, 50% as bǎi fēn zhī wǔshí) or stay digits.
NUMBER_WORDS = "ling|yi|yao|er|liang|san|si|wu|liu|qi|ba|jiu|shi|bai|qian|wan|dian|fen|ban|ke|zhi"
TIME_WORDS = NUMBER_WORDS + "|cha|guo|zheng"  # 7:55 as chà wǔ fēn bā diǎn
EXTRA_READINGS = {"嗯": {"en"}}  # textbook spelling that pypinyin lacks (it has n and ng)


def letters(text):
    """Lower-case letters and digits only, without tone marks."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if c not in TONE_MARKS)
    return "".join(c for c in unicodedata.normalize("NFC", text) if c.isalnum())


def pattern(term):
    """A regex for every way to spell the term, or None if a character has no known reading."""
    spoken = term.split("｜")[-1]  # sentence-pattern cards give pinyin for the example only
    spoken = unicodedata.normalize("NFKC", spoken)  # full-width Ａ and ２ become A and 2
    parts = []
    for char in re.findall(r"[0-9]+(?:[.:][0-9]+)*|.", spoken):
        if char[0] in "0123456789":
            digits = re.sub(r"\D", "", char)
            words = TIME_WORDS if ":" in char else NUMBER_WORDS
            parts.append(f"(?:{digits}|(?:{words})+)")
        elif char == "儿":
            parts.append("(?:er|r)")
        elif char.isalpha() and not unicodedata.name(char, "").startswith("CJK"):
            parts.append(re.escape(letters(char)))
        elif char.isalpha() or char == "〇":
            found = pinyin(char, style=Style.NORMAL, heteronym=True, v_to_u=True, errors="ignore")
            readings = {letters(r) for r in (found[0] if found else ())} | EXTRA_READINGS.get(char, set())
            if not readings:
                return None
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
                errors += 1
                print(f"ERROR sets/{path.name}:{n}  {term}  has a character with no known reading; add it to EXTRA_READINGS")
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

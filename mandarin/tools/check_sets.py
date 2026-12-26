"""Check the card format in sets/*.tsv, and that sets.json and sets/ list the same files.

Usage: python3 mandarin/tools/check_sets.py [cards | manifest]   (both by default)
The format is the one in mandarin/README.md: characters<TAB>pinyin — English
"""
import json
import pathlib
import re
import sys
import unicodedata

MANDARIN = pathlib.Path(__file__).resolve().parent.parent
SETS = MANDARIN / "sets"
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3007]")
TONE_MARKS = "\u0304\u0301\u030c\u0300"  # macron, acute, caron, grave


def pinyin_problem(pinyin, term):
    if HAN.search(pinyin):
        return "pinyin contains Chinese characters"
    if not re.search(r"[A-Za-z]", unicodedata.normalize("NFD", pinyin)):
        return "pinyin has no letters"
    term, pinyin = (unicodedata.normalize("NFKC", text) for text in (term, pinyin))
    numbered = re.findall(r"[a-zü]+[1-5](?![0-9])", pinyin, re.I)
    if any(n.lower() not in term.lower() for n in numbered):  # K3 or MP3 copied from the term is fine
        return "pinyin uses tone numbers, not tone marks"
    for char in unicodedata.normalize("NFC", pinyin):
        base, *marks = unicodedata.normalize("NFD", char)
        if char.isalpha() and not (base.isascii() and all(m in TONE_MARKS + "\u0308" for m in marks)):
            return f"{char!r} is not a pinyin letter"
    return None


def line_problem(line):
    if not line.strip():
        return "blank line"
    if len(line.splitlines()) != 1 or line.splitlines()[0] != line:
        return "stray line-break character (lines must end with a plain newline)"
    if line.count("\t") != 1:
        return f"needs exactly one tab, found {line.count(chr(9))}"
    term, definition = line.split("\t")
    if term != term.strip() or definition != definition.strip():
        return "extra space at the start or end of the term or definition"
    if "\ufeff" in line:
        return "byte-order mark"
    if not HAN.search(term):
        return "term has no Chinese characters"
    pinyin, dash, english = definition.partition(" — ")
    if not dash:
        return "definition needs ' — ' between pinyin and English"
    if not pinyin.strip() or not english.strip():
        return "pinyin or English is empty"
    return pinyin_problem(pinyin, term)


def check_cards():
    errors, cards = [], 0
    for path in sorted(SETS.glob("*.tsv")):
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError as error:
            errors.append(f"sets/{path.name}: not UTF-8 ({error})")
            continue
        if not text.strip():
            errors.append(f"sets/{path.name}: no cards")
            continue
        for n, line in enumerate(text.removesuffix("\n").split("\n"), 1):
            cards += 1
            problem = line_problem(line)
            if problem:
                errors.append(f"sets/{path.name}:{n}: {problem}: {line!r}")
    if not cards:
        errors.append("no cards found in sets/")
    print(f"{cards} card lines checked")
    return errors


def check_manifest():
    errors, listed = [], []
    entries = json.loads((MANDARIN / "sets.json").read_text(encoding="utf-8"))
    for n, entry in enumerate(entries, 1):
        for key in ("file", "title", "group"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                errors.append(f"sets.json entry {n}: {key!r} is missing or empty")
        listed.append(entry.get("file"))
    files = sorted(p for p in SETS.iterdir() if not p.name.startswith("."))
    names = {p.name for p in files}
    for name in sorted({x for x in listed if x and listed.count(x) > 1}):
        errors.append(f"sets.json lists {name} more than once")
    for name in sorted({x for x in listed if x} - names):
        errors.append(f"sets.json lists {name}, which is not in sets/")
    for name in sorted(names - set(listed)):
        errors.append(f"sets/{name} is not listed in sets.json")
    for path in files:
        if path.suffix != ".tsv" or not path.is_file():
            errors.append(f"sets/{path.name} must be a .tsv file, or its cards are not checked")
    seen = {}
    for path in files:
        if path.is_file():
            first = seen.setdefault(path.read_bytes(), path.name)
            if first != path.name:
                errors.append(f"sets/{path.name} is a copy of sets/{first}")
    print(f"{len(listed)} entries in sets.json, {len(names)} files in sets/")
    return errors


def main():
    checks = {"cards": check_cards, "manifest": check_manifest}
    chosen = sys.argv[1:] or list(checks)
    if not set(chosen) <= set(checks):
        raise SystemExit(__doc__)
    errors = [error for name in chosen for error in checks[name]()]
    for error in errors:
        print(f"ERROR {error}")
    print("FAILED" if errors else "OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

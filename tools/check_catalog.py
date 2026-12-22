#!/usr/bin/env python3
"""Check the translation catalog (tools/catalog.py), as the translations repository's CI does.

- catalog/ has one file per translated language in hugo.toml, and no other;
- a text is in a file once: two entries for one English text, which a merge
  can leave behind, need a context or one choice;
- every entry is a plain string or {"value", "_ai": true, "_seeded", "_source"},
  and belongs to a text a product uses;
- a translation keeps the {placeholders}, the HTML tags, the protected terms and the
  radio values of its English. A machine translation of an older English
  text (_source) is held to that too: tools/catalog.py drops it otherwise.

Exit 0 = valid, 1 = problems (printed).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import catalog
import protected
from common import ISO_DATE, ROOT, Problem, rel, report, string_value

HASH = re.compile(r"^[0-9a-f]{8}$")
SHOWN = 60   # characters of an English text in a message


def shown(id_: str) -> str:
    text, _, context = id_.partition(catalog.SEP)
    text = text if len(text) <= SHOWN else text[:SHOWN] + "…"
    return repr(text) + (f" ({context})" if context else "")


def pairs(path: Path) -> tuple[dict, list[str]]:
    """(the object in a JSON file, its keys that appear twice)."""
    twice: list[str] = []

    def collect(items):
        found = {}
        for key, value in items:
            if key in found:
                twice.append(key)
            found[key] = value
        return found

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=collect), twice


def entry_problem(entry) -> str | None:
    if isinstance(entry, str):
        return None if entry.strip() else "empty"
    if not isinstance(entry, dict):
        return "must be a string or a machine entry"
    if set(entry) - {"value", "_ai", "_seeded", "_source"} or entry.get("_ai") is not True:
        return 'a machine entry holds "value", "_ai": true, "_seeded" and sometimes "_source"'
    if not isinstance(entry.get("value"), str) or not entry["value"].strip():
        return "empty"
    if not ISO_DATE.match(str(entry.get("_seeded"))):
        return "_seeded must be a date"
    if "_source" in entry and not HASH.match(str(entry["_source"])):
        return "_source must be 8 hex characters"
    return None


def check(root: Path = ROOT) -> list[Problem]:
    found: list[Problem] = []
    used: set[str] = set()
    for path in sorted((root / "products").glob("*.json")):
        name = rel(path, root)
        try:
            keys, twice = pairs(path)
        except json.JSONDecodeError as e:
            found.append(Problem(name, f"invalid JSON: {e}"))
            continue
        found += [Problem(name, f"key {key!r} appears twice") for key in twice]
        used |= set(keys.values())
    langs = catalog.translated(root)
    for path in sorted((root / "catalog").glob("*.json")):
        if path.stem not in langs:
            found.append(Problem(rel(path, root), f"language {path.stem!r} is not in hugo.toml"))
    terms = protected.load_terms(root)
    for lang in langs:
        path = catalog.catalog_file(root, lang)
        name = rel(path, root)
        if not path.is_file():
            found.append(Problem(name, "missing (every language in hugo.toml needs a catalog file)"))
            continue
        try:
            entries, twice = pairs(path)
        except json.JSONDecodeError as e:
            found.append(Problem(name, f"invalid JSON: {e}"))
            continue
        found += [Problem(name, f"{shown(id_)} has two translations: keep one, or give one a context "
                                "(README, A text with two meanings)") for id_ in twice]
        for id_, entry in entries.items():
            if id_ not in used:
                found.append(Problem(name, f"{shown(id_)}: no product uses this text"))
                continue
            problem = entry_problem(entry)
            if problem:
                found.append(Problem(name, f"{shown(id_)}: {problem}"))
                continue
            found += [Problem(name, f"{shown(id_)}: {msg}")
                      for msg in protected.changed(catalog.text_of(id_), string_value(entry), terms)]
    return found


def main() -> int:
    return report(check(), "catalog ok")


if __name__ == "__main__":
    sys.exit(main())

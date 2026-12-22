#!/usr/bin/env python3
"""The translation catalog: every interface text once, for every product (spec section 6.7).

The translations repository holds

  catalog/<lang>.json      {"<English text>": <translation>}, sorted by text
  products/<product>.json  {"<key of the product>": "<English text>"}

A translation is a plain string (reviewed by a person) or a machine entry
{"value", "_ai": true, "_seeded": date}. Two products, or two keys, with the
same English text share one translation. Where that text means two things,
its key in both files gets a context after the character U+0004, as gettext
does: "Close\\u0004dialog.close". The context tells the translator which
meaning it is; a visitor never sees it.

When a product changes an English text, the translation of the old text
moves along as long as nobody translated the new one, with "_source", the
hash of the English it was made from. The product keeps showing it, and
tools/seed_strings.py replaces it, unless a person had reviewed it.

Usage (tools/sync_i18n.py does this for the site itself):
  catalog.py put <product> <file>
      Bring the catalog up to date with a product's texts. The file is
      {"en": {key: text}, "<lang>": {key: text}, ...}: English, and the
      languages the product writes by hand, which count as reviewed.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import protected
from common import ROOT, is_ai, languages, load_json, string_value
from source_hash import string_hash

SEP = "\x04"   # between a text and its context, as in gettext


def ident(text: str, context: str = "") -> str:
    """The catalog key of an English text."""
    return f"{text}{SEP}{context}" if context else text


def text_of(id_: str) -> str:
    return id_.split(SEP, 1)[0]


def dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def catalog_file(root: Path, lang: str) -> Path:
    return root / "catalog" / f"{lang}.json"


def load(root: Path, lang: str) -> dict:
    path = catalog_file(root, lang)
    return load_json(path) if path.is_file() else {}


def save(root: Path, lang: str, entries: dict) -> None:
    dump(catalog_file(root, lang), dict(sorted(entries.items())))


def products(root: Path) -> dict[str, dict[str, str]]:
    """{product: {key: catalog key}}, by product name."""
    return {p.stem: load_json(p) for p in sorted((root / "products").glob("*.json"))}


def translated(root: Path) -> list[str]:
    return [l.key for l in languages(root) if l.key != "en"]


def labels(root: Path, only: str | None = None) -> dict[str, str]:
    """{label: catalog key} of every text in use, or of one product's texts.

    The label is the product key that uses the text first. It names a text in
    reports and tells the model where in the interface the text stands."""
    found: dict[str, str] = {}
    seen = set()
    for product, keys in products(root).items():
        if only and product != only:
            continue
        for key, id_ in keys.items():
            if id_ not in seen:
                seen.add(id_)
                found[key if key not in found else f"{product}/{key}"] = id_
    return found


def stale(entry) -> bool:
    """A machine translation made from an older English text than its key."""
    return is_ai(entry) and "_source" in entry


def moved(entry, old: str):
    """An entry as it goes along to a changed English text."""
    if not is_ai(entry):
        return entry
    return {**entry, "_source": entry.get("_source") or string_hash(text_of(old))}


def separate(ids: dict[str, str], variant: dict[str, tuple]) -> dict[str, str]:
    """Give keys that share a text but not their translations a context each.

    The variant most keys use keeps the plain text; the others get the name of
    their first key as context."""
    groups: dict[str, dict[tuple, list[str]]] = {}
    for key, id_ in ids.items():
        groups.setdefault(id_, {}).setdefault(variant[key], []).append(key)
    out = dict(ids)
    for id_, variants in groups.items():
        for keys in sorted(variants.values(), key=len, reverse=True)[1:]:
            out.update({key: ident(text_of(id_), keys[0]) for key in keys})
    return out


def build(root: Path, product: str, en: dict[str, str], tables: dict[str, dict]) -> None:
    """Start the catalog from one product's tables {lang: {key: entry}}.

    Only for the move to the catalog: table() then gives back each table as it was."""
    ids = separate({k: ident(t) for k, t in en.items()},
                   {k: tuple(json.dumps(tables[l].get(k), ensure_ascii=False) for l in sorted(tables)) for k in en})
    dump(root / "products" / f"{product}.json", ids)
    for lang, table_ in tables.items():
        entries = {}
        for key, id_ in ids.items():
            entry = table_.get(key)
            if entry is None:
                continue
            if is_ai(entry) and entry.get("_source") == string_hash(en[key]):
                entry = {k: v for k, v in entry.items() if k != "_source"}
            entries[id_] = entry
        save(root, lang, entries)


def put(root: Path, product: str, en: dict[str, str], reviewed: dict[str, dict[str, str]] | None = None) -> list[str]:
    """Bring products/<product>.json and the catalog up to date with a product's texts.

    reviewed holds the languages the product writes by hand. Returns a line for
    every text that got a context, because its translations differ."""
    reviewed = reviewed or {}
    before = products(root)
    old = before.get(product, {})
    others = {id_ for name, keys in before.items() if name != product for id_ in keys.values()}
    catalogs = {lang: load(root, lang) for lang in translated(root)}
    unknown = sorted(set(reviewed) - set(catalogs))
    if unknown:
        raise ValueError(f"{', '.join(unknown)}: not a translated language in hugo.toml")
    terms = protected.load_terms(root)

    # A key keeps its catalog key, context included, while its English stays the same.
    ids = {key: old[key] if key in old and text_of(old[key]) == text else ident(text) for key, text in en.items()}
    ids = separate(ids, {key: tuple(reviewed[l].get(key) for l in sorted(reviewed)) for key in en})

    def clashes(key: str) -> bool:
        """Another product shares this text, and this product's translation cannot stand in for it.

        A translation that differs often means the text does: "Release" is a noun on one
        page and a button on another. The other product keeps what it shows."""
        id_ = ids[key]
        if id_ not in others:
            return False
        for lang, table_ in reviewed.items():
            if key not in table_:
                continue
            theirs = catalogs[lang].get(id_)
            if old.get(key) != id_ and theirs is not None and string_value(theirs) != table_[key]:
                return True
            if protected.changed(en[key], table_[key], terms):
                return True
        return False

    clashing = [key for key in en if clashes(key)]
    first: dict[str, str] = {}
    for key in clashing:
        first.setdefault(ids[key], key)
    ids.update({key: ident(en[key], first[ids[key]]) for key in clashing})

    for key, id_ in ids.items():
        was = old.get(key)
        if was is None or was == id_:
            continue
        for entries in catalogs.values():
            text = string_value(entries.get(was))
            if id_ not in entries and text is not None and not protected.changed(en[key], text, terms):
                entries[id_] = entries[was] if text_of(was) == en[key] else moved(entries[was], was)
    for lang, table_ in reviewed.items():
        catalogs[lang].update({ids[key]: text for key, text in table_.items() if key in ids})

    used = others | set(ids.values())
    dump(root / "products" / f"{product}.json", ids)
    for lang, entries in catalogs.items():
        save(root, lang, {id_: e for id_, e in entries.items() if id_ in used})
    count = Counter(id_ for id_ in ids.values() if id_ not in set(old.values()) and SEP in id_)
    return [f"{id_.replace(SEP, ' | ')}: {n} key(s)" for id_, n in sorted(count.items())]


def table(root: Path, product: str, lang: str) -> dict:
    """{key: entry} of one product in one language, each machine entry with its _source hash."""
    entries = load(root, lang)
    found = {}
    for key, id_ in products(root).get(product, {}).items():
        entry = entries.get(id_)
        if is_ai(entry):
            entry = {**entry, "_source": entry.get("_source") or string_hash(text_of(id_))}
        if entry is not None:
            found[key] = entry
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("put", help="bring the catalog up to date with a product's texts")
    p.add_argument("product")
    p.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    tables = load_json(args.file)
    en = tables.pop("en")
    for line in put(ROOT, args.product, en, tables):
        print(f"own context: {line}")
    print(f"{args.product}: {len(en)} keys, {len(labels(ROOT, args.product))} texts; "
          f"{len(labels(ROOT))} texts in the catalog")
    return 0


if __name__ == "__main__":
    sys.exit(main())

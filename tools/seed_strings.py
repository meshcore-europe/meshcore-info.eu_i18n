#!/usr/bin/env python3
"""Seed catalog/<lang>.json with a language model (spec sections 6.3 and 6.7).

Runs in the translations repository. Fills the texts a product uses that
have no translation yet, and machine translations whose English changed
since they were seeded (they carry _source, tools/catalog.py); with
--reseed-ai also replaces every other machine translation. Never touches a
plain string: that is a human translation. A claude-* model gets the texts in
batches of 200 per request (measured on 200 nl strings, 26 October 2026:
5,700 input tokens against 13,700 in batches of 40, the same grader
findings; one request per string costs about 10 times more); a local model
gets one text per request. A translation that changes the {placeholders} or
HTML tags, drops a protected term or alters a radio value is skipped and
stays untranslated, so bad output never reaches the file. The file is
written after every batch, so a stopped run goes on where it was. Written
entries are {"value": ..., "_ai": true, "_seeded": today}.

Usage:
  seed_strings.py [--langs nl,de] [--product info] [--keys 'hero_*,device.*'] [--reseed-ai] [--limit N] [--dry-run]
  (endpoint and model: see tools/llm.py)
"""

from __future__ import annotations

import argparse
import fnmatch
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

import catalog
import protected
from common import ROOT, Language, is_ai, languages

Translate = Callable[[str, Language], str]
TranslateBatch = Callable[[dict[str, str | dict], Language], dict[str, str | Exception]]
BATCH = 200


def matches(key: str, patterns: list[str] | None) -> bool:
    return not patterns or any(fnmatch.fnmatchcase(key, p) for p in patterns)


def pending(texts: dict[str, str], entries: dict, reseed_ai: bool, patterns: list[str] | None = None) -> list[str]:
    """Labels of the texts this language should (re)translate; patterns limit them (shell globs)."""
    found = []
    for label, id_ in texts.items():
        entry = entries.get(id_)
        if matches(label, patterns) and (entry is None or catalog.stale(entry) or (reseed_ai and is_ai(entry))):
            found.append(label)
    return found


def check(source: str, text: str, terms: list[str]) -> list[str]:
    return ["empty"] if not text.strip() else protected.changed(source, text, terms)


def one_by_one(translate: Translate) -> TranslateBatch:
    """A batch translator that asks for one text at a time."""
    def batch(texts: dict[str, str | dict], lang: Language) -> dict[str, str | Exception]:
        out: dict[str, str | Exception] = {}
        for label, text in texts.items():
            try:
                out[label] = translate(text["english"] if isinstance(text, dict) else text, lang)
            except Exception as e:  # endpoint trouble: leave it for the next run
                out[label] = e
        return out
    return batch


def seed_language(root: Path, lang: Language, translate: Translate | None, reseed_ai: bool = False,
                  limit: int | None = None, today: str | None = None,
                  translate_batch: TranslateBatch | None = None, patterns: list[str] | None = None,
                  product: str | None = None, size: int = BATCH) -> tuple[int, list[str]]:
    """Translate one language's pending texts; returns (written, skipped messages).

    With translate_batch, the texts go in batches of size per request."""
    today = today or date.today().isoformat()
    texts = catalog.labels(root, product)
    entries = catalog.load(root, lang.key)
    terms = protected.load_terms(root)
    todo = pending(texts, entries, reseed_ai, patterns)[:limit]
    ask = translate_batch or one_by_one(translate)
    written, skipped = 0, []
    for start in range(0, len(todo), size):
        batch: dict[str, str | dict] = {}
        for label in todo[start:start + size]:
            english, entry = catalog.text_of(texts[label]), entries.get(texts[label])
            batch[label] = {"english": english, "earlier": entry["value"]} if catalog.stale(entry) else english
        try:
            answers = ask(batch, lang)
        except Exception as e:  # endpoint trouble: leave the batch for the next run
            answers = {label: e for label in batch}
        before = written
        for label in batch:
            text = answers.get(label, ValueError("missing from the answer"))
            if isinstance(text, Exception):
                skipped.append(f"{label}: endpoint error {text}")
                continue
            problems = check(catalog.text_of(texts[label]), text, terms)
            if problems:
                skipped.append(f"{label}: {'; '.join(problems)}")
                continue
            entries[texts[label]] = {"value": text, "_ai": True, "_seeded": today}
            written += 1
        if written > before:
            catalog.save(root, lang.key, entries)
    return written, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--langs", help="comma-separated language keys (default: all)")
    parser.add_argument("--product", help="only the texts of one product, such as analyser (default: all)")
    parser.add_argument("--keys", help="comma-separated key patterns such as 'hero_*,device.*' (default: all)")
    parser.add_argument("--reseed-ai", action="store_true", help="also replace current machine strings")
    parser.add_argument("--limit", type=int, help="at most N strings per language")
    parser.add_argument("--dry-run", action="store_true", help="count pending strings, call nothing")
    args = parser.parse_args(argv)
    wanted = set(args.langs.split(",")) if args.langs else None
    patterns = args.keys.split(",") if args.keys else None
    targets = [l for l in languages(ROOT) if l.key != "en" and (wanted is None or l.key in wanted)]
    if args.dry_run:
        for lang in targets:
            texts, entries = catalog.labels(ROOT, args.product), catalog.load(ROOT, lang.key)
            print(f"{lang.key}: {len(pending(texts, entries, args.reseed_ai, patterns)[:args.limit])} pending")
        return 0
    import llm
    config = llm.Config.from_env()
    translate = llm.translator(config, "string")
    translate_batch = llm.batch_translator(config) if config.model.startswith("claude-") else None
    for lang in targets:
        written, skipped = seed_language(ROOT, lang, translate, args.reseed_ai, args.limit,
                                         translate_batch=translate_batch, patterns=patterns,
                                         product=args.product)
        print(f"{lang.key}: wrote {written}, skipped {len(skipped)}", flush=True)
        for message in skipped:
            print(f"  skipped {message}")
    if config.model.startswith("claude-"):
        print(f"spent: {llm.spent()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

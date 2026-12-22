# MeshCore translations

Translations of [meshcore-info.eu](https://meshcore-info.eu), the
non-commercial community guide to MeshCore in Europe, and of the
[MeshCore Analyzer](https://meshcore-analyzer.eu), into 33 languages. The
guide itself lives in [meshcore-europe/meshcore-info.eu](https://github.com/meshcore-europe/meshcore-info.eu);
this repository holds only the translated text, so translators can work
without touching any code.

The conventions follow [kiekr-i18n](https://github.com/marcelverdult/kiekr-i18n)
and share its MeshCore glossaries.

## What is here

| Path | What | Edit it? |
|---|---|---|
| `catalog/<lang>.json` | Interface text of both sites: menus, buttons, labels, descriptions. Each English text is in it once | Yes |
| `content/<lang>/*.md` | Translated pages | Yes |
| `products/<product>.json` | Which English text each place in a product uses: `info` (meshcore-info.eu) and `analyser` | Only to add a context, see below |
| `content/en/` | The English pages | No: copied from the site |
| `glossary/` | Agreed translations of MeshCore terms, and `protected.txt`: terms that are never translated | No: copied from the site, which syncs most of them from kiekr-i18n. Suggest changes in an issue |
| `tools/`, `hugo.toml` | Checks and seeders | No: copied from the site |

Languages: nl, de, fr, es, it, pl, pt (European Portuguese), cs, sv, da, nb,
fi, hu, ro, el, fy, bg, hr, et, ga, lv, lt, mt, sk, sl, sr (Latin script), uk,
ca, eu, gl, cy, lb, ar (Arabic, written right to left: keep commands,
addresses and radio values as they are). A language shows on the site once its home page,
`content/<lang>/_index.md`, is translated. Not every language has a glossary
yet.

## How to improve a translation

Working with an AI agent? [AGENTS.md](AGENTS.md) has the steps for it.

Every machine-translated page on the site has a link "Help improve this
translation" that opens the file here on GitHub.

**A page** (`content/<lang>/<page>.md`): fix the wording, then change
`status: ai` to `status: human` in the `translation` block at the top. Keep
the structure of the English page: the same headings, heading ids such as
`{#legal}`, links, shortcodes such as `{{< callout >}}`, code, paragraphs,
numbers and names. Do not change `source_hash` unless you checked the page against the
current English version; then set it to what
`python tools/source_hash.py content/en/<page>.md` prints.
Leave `fields` and `sections` as they are: the seeder uses them to translate
only what changes in English.

**Interface text** (`catalog/<lang>.json`): find the English text and replace
its machine entry `{"value": "...", "_ai": true, "_seeded": "..."}` by a plain
string `"..."`. Keep `{placeholders}` such as `{shown}` as they are. The
translation then shows everywhere that text is used, on both sites.

The analyser's Dutch and German are written by hand in its own repository and
come in from there. A change to one of those texts here is overwritten by the
next export.

**A text with two meanings.** "Close" can be a button or a distance. When one
translation cannot serve both, give one of them a context: the English text,
then the character U+0004 (`\u0004` in JSON), then a word that says which one
it is. In `products/<product>.json`, change the value of that key to
`"Close\u0004distance"`, and add an entry with the same text and context to
`catalog/<lang>.json`. The exports keep it, and add one on
their own where the analyser's Dutch or German differs from what is here. A visitor never sees the context.

A plain string and a `status: human` page count as reviewed. The seeders
never overwrite reviewed text, and CI rejects a change that turns reviewed
text back into machine text.

## Checks

```sh
python -m pip install -r requirements-dev.txt
bash tools/ci.sh
```

CI runs the same on every pull request. A translated page must keep the
English page's headings, heading ids, links, shortcodes, code and number of
paragraphs, lists and tables;
`glossary/protected.txt` terms and radio values such as `869.618 MHz` stay
unchanged.

## Machine translations (maintainers)

`tools/seed_strings.py` and `tools/seed_pages.py` fill missing or outdated
text with a language model on your own computer (OpenAI-compatible API, set
`LLM_ENDPOINT` and `LLM_MODEL`), or with Claude through the Claude Code CLI
(`LLM_MODEL=claude-opus-5-5`, `LLM_EFFORT=low`; a page then goes in one
request that translates it as a native writer would, and a second one at
effort medium rewrites it without the patterns of generated text). They only fill missing text
and outdated machine translations (a page by its `source_hash`, an interface
text by its `_source`, which it gets when its English changes), never reviewed text;
`--product analyser` limits the interface texts to one product, and `--reseed-ai` also
redoes current machine translations.

`tools/grade_copy.py` holds the translations to the site's copy guide
(`docs/design/ui-copy.md` in the site repository) with search rules, per
language: informal address, no em dash, numbers and terms kept, sentence
length, no word that mixes Latin with Cyrillic or Greek letters, and more. `--check` fails on a hard rule; CI runs it with `--since` on what a pull
request changes. `tools/judge.py` asks Claude
whether a translation keeps the meaning of the English and reads as written
in its language.

## How text flows

1. English changes on the site or in the analyser. On every push to its main,
   the workflow `export-i18n` there brings `products/` and the catalog here up to
   date (`tools/catalog.py`) and commits. The site's also copies the English
   pages, the glossaries and the tools.
2. Translators and seeders update `catalog/` and `content/<lang>/` here.
3. Within the hour after a merge here, each product opens a pull request with its
   import (`i18n/import`). Its CI checks the result, and a maintainer merges it
   before it goes live.

## Licence

Translations are licensed under CC BY 4.0, like the site's text.

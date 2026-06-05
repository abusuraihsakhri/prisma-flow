# 🔬 prisma-flow

> Generate publication-ready PRISMA 2020 flow diagrams from the command line — no RevMan, no watermarks.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

RevMan is clunky. Web tools are ugly and watermarked. **prisma-flow** takes your screening numbers and outputs a clean, standards-compliant PRISMA 2020 flow diagram as SVG (or PNG) — in one command.

---

## Features

- ✅ **PRISMA 2020 compliant** — follows Page et al., BMJ 2021;372:n71
- 🖼️ **SVG output** — vector format, scales to any size, journal-ready
- 🖼️ **PNG output** — optional, requires `cairosvg`
- 📋 **JSON config support** — store your numbers in a reusable file
- ✅ **Input validation** — catches logical errors (e.g. duplicates > records)
- 🔒 **XSS-safe** — all text inputs are XML-escaped before rendering
- 📦 **Zero runtime deps** for SVG (only `click` for the CLI)

---

## Installation

```bash
pip install prisma-flow
```

For PNG export (optional):
```bash
pip install "prisma-flow[png]"
```

From source:
```bash
git clone https://github.com/your-username/prisma-flow
cd prisma-flow
pip install -e .
```

---

## Quick Start

### Via flags

```bash
prisma-flow \
  --databases 5421 --duplicates 1203 \
  --other 42 \
  --screened 4260 --excluded-screening 3890 \
  --retrieval 370 --not-retrieved 14 \
  --eligible 356 \
  --included 28 \
  --reason "Wrong population:145" \
  --reason "Wrong outcome:83" \
  --reason "Wrong design:72" \
  --reason "Duplicate:28" \
  --output diagram.svg
```

### Via JSON config (recommended for reuse)

```bash
prisma-flow --from-json example_config.json --output diagram.svg
```

**`example_config.json`:**
```json
{
  "databases_n": 5421,
  "databases_duplicates": 1203,
  "other_sources_n": 42,
  "other_duplicates": 5,
  "screened": 4260,
  "excluded_screening": 3890,
  "sought_retrieval": 370,
  "not_retrieved": 14,
  "assessed_eligibility": 356,
  "included": 28,
  "title": "PRISMA 2020 Flow Diagram",
  "review_type": "Systematic Review and Meta-Analysis",
  "exclusion_reasons": [
    { "reason": "Wrong population",   "count": 145 },
    { "reason": "Wrong intervention", "count": 82  },
    { "reason": "Wrong outcome",      "count": 56  },
    { "reason": "Wrong study design", "count": 28  },
    { "reason": "Duplicate",          "count": 17  }
  ]
}
```

---

## Options Reference

| Flag | Short | Description |
|------|-------|-------------|
| `--databases` | `-d` | Records from database searches |
| `--duplicates` | `-D` | Duplicates removed |
| `--other` | `-o` | Records from other sources |
| `--other-duplicates` | | Duplicates from other sources |
| `--screened` | `-s` | Records screened (title/abstract) |
| `--excluded-screening` | `-es` | Excluded at title/abstract screening |
| `--retrieval` | `-r` | Reports sought for retrieval |
| `--not-retrieved` | `-nr` | Reports not retrieved |
| `--eligible` | `-e` | Reports assessed for full-text eligibility |
| `--included` | `-i` | Studies included in review |
| `--reason` | `-R` | Full-text exclusion reason: `'Label:count'` (repeatable) |
| `--title` | `-t` | Diagram title |
| `--review-type` | | Review type label (default: `Systematic Review`) |
| `--from-json` | | Load all inputs from JSON file |
| `--output` | `-O` | Output path (`.svg` or `.png`) |

---

## PRISMA 2020 Reference

This tool implements the flow diagram described in:

> Page MJ, McKenzie JE, Bossuyt PM, et al. The PRISMA 2020 statement: an updated guideline for reporting systematic reviews. *BMJ* 2021;372:n71. doi:10.1136/bmj.n71

---

## Project Structure

```
prisma-flow/
├── prisma_flow/
│   ├── __init__.py
│   ├── cli.py          # Click CLI entry point
│   ├── model.py        # Data model + validation
│   └── renderer.py     # Pure SVG generation (stdlib only)
├── tests/
│   └── test_prisma_flow.py
├── example_config.json
├── pyproject.toml
├── LICENSE
└── README.md
```

---

## Running Tests

```bash
pip install pytest
pytest tests/
```

---

## License

MIT — see [LICENSE](LICENSE)

---

*Built by [Abu Suraih](https://github.com/your-username) · Part of the MedStats open-source toolkit*


Developed by Dr. Abu Suraih Sakhri

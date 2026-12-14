# Pol Studio — RTL / BiDi engineering for AI products

A measurement kit for one narrow, repeatedly-reported defect class: **Persian (and other
right-to-left) text rendering broken in chat and AI interfaces**.

Everything here runs locally, has no dependency on a paid service, and every claim below is
reproduced by a command in this repository.

## What is in here

| File | What it does |
|---|---|
| `index.html` | Public capability page (English) |
| `fa.html` | همان صفحه به فارسی، `lang="fa"` + `dir="rtl"` + two-way `hreflang` |
| `fixture/demo-page.html` | A deliberately defective 567-byte page, used as a **positive control** |
| `fixture/demo-findings.json` | The engine's measured output on that fixture |
| `tools/rtl_audit.js` | Static RTL/localization audit engine (Node) |
| `tools/bidi_harness.py` | UAX #9 first-strong detection **that actually skips neutral characters**, Persian input normalization, code-island and streaming-jump risk |
| `tools/rendered_bidi_test.py` | **Rendered** transcript test: headless Chromium, pixel geometry, with a negative control |

## Reproduce every number

```
node tools/rtl_audit.js fixture/demo-page.html        # the defective fixture must produce findings
python3 tools/bidi_harness.py --selftest              # 16/16 direction, 5/5 normalization
python3 tools/rendered_bidi_test.py                   # fixed UI: 0 defects, broken UI: 2 defects
python3 tools/rendered_bidi_test.py --langtest        # 8/8 language detection
```

`rendered_bidi_test.py` needs a browser once per machine:
`pip3 install playwright && python3 -m playwright install chromium`.
If the browser is missing it **exits 3** and says so — it never silently reports "pass".

## Why pixel geometry and not the `direction` property

In both the fixed and the broken interface of `rendered_bidi_test.py`,
`getComputedStyle(el).direction` reports `ltr`. `unicode-bidi: plaintext` resolves direction
**per paragraph** and does not change the computed value of the element. An audit that only
reads `dir=` or `direction` therefore calls a correct interface broken and a broken interface
correct. The only reliable check is comparing the rendered geometry of the first and last token.

## Why the defect is usually invisible to its vendor

On the deliberately broken interface, a fully Persian sentence still renders correctly
(`first_x=168 > last_x=13`). The defect only appears in **mixed** and **numbered** content
(`first_x=169 < last_x=225`). Vendors test with one simple Persian sentence, see it work,
and ship. The test suite here therefore always includes four classes: plain Persian,
mixed with Latin, numbered, and code.

## Stated limits (what this kit does *not* do)

* No browser is required for `rtl_audit.js` or `bidi_harness.py`; they read bytes, not pixels.
* `rendered_bidi_test.py` measures its own fixture by default. Pointing it at a third-party
  product requires that product to be reachable and, for chat widgets, the composer to be open.
* Language detection cannot distinguish Persian from Arabic when a text contains none of
  `پ چ ژ گ ی ک`; it reports `ar-or-fa` in that case and never claims `fa`.
* Digits are excluded from script detection: U+06F0–06F9 (Persian) and U+0660–0669 (Arabic)
  fall inside the Arabic-script block but are not letters.

## Contact

Mahsa Khani — Pol Studio · `mahsakhany02@gmail.com`

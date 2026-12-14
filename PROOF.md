# Measured results (2026-12-14)

Numbers below are printed by the tools in this repository, not transcribed by hand.

## `bidi_harness.py --selftest`
* first-strong direction (UAX #9 P2/P3, neutral characters skipped): **16/16 · recall 100%**
* Persian input normalization (`ي→ی`, `ك→ک`, `١٢٣→۱۲۳`, half-space): **5/5**
* exit code: **0**

Edge cases that are covered and often get wrong answers:

| Input | Result | Why |
|---|---|---|
| `1. سلام` | rtl | `EN`/`CS`/`ON` are skipped |
| `$5,947 قسطِ ماهانه` | rtl | `ET`/`CS`/`EN` are skipped |
| `«سلام»` | rtl | guillemets are `ON` |
| `\u200eسلام` (LRM) | **ltr** | LRM is itself a strong `L` |
| `۱۲۳ ۴۵۶` | neutral | no strong character at all |

## `rendered_bidi_test.py`
| Interface | Defects found | Pixel evidence |
|---|---|---|
| Fixed (`unicode-bidi: plaintext`, `text-align: start`) | **0** | `fa_plain` first=589 > last=434 · `fa_mixed` 606>312 · `fa_digits` 613>381 · `en_plain` 13<222 |
| Broken (`direction: ltr`, `text-align: left`) | **2** | `fa_mixed` 169 **<** 225 · `fa_digits` 13 **<** 32 — Persian reads reversed |

The negative control exists on purpose: a test that cannot fail proves nothing.

## `rendered_bidi_test.py --langtest`
**8/8 · recall 100% · exit 0**, including the honest limit that a Persian text without
`پ چ ژ گ ی ک` is reported `ar-or-fa`, not `fa`.

## Demand-side evidence for this defect class (public, first-party)
| Project | Measured state |
|---|---|
| `NousResearch/hermes-agent` #41454 (repo with 271,591 stars) | issue open since 2026-06-07, labels `type/feature, comp/tui, P3` |
| same repo, PR #41462 | **open, not merged** (+85/-3, 3 files); reviewer: "detector does not actually skip neutral characters", "needs rendered transcript tests" |
| `deepseek-ai/DeepSeek-LLM` #82 | "Critical RTL/Persian Support Issue — 80M+ Users Affected", open since 2025-12-23 with **0 comments** |
| `zai-org/feedback` #1247 (ZCode Desktop) | closed as *not planned*; community built `nimaone/zcode-rtl-plugin` |
| `makecindy/cindy` #10114 | report with a file/line table and a ready CSS patch ⇒ **merged the same day** (#10188) |

The difference between the last row and the others is report quality, not effort.

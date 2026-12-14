#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bidi_harness.py — مهارِ آزمونِ راست‌به‌چپ/دوجهتی برایِ رابط‌هایِ چتِ هوشِ مصنوعی

چرا این ابزار وجود دارد (۲۰۲۶-۱۲-۱۴، سنجشِ شخصِ اول):
  پنج پروژهٔ مستقل در ۲۰۲۵–۲۰۲۶ به یک دیوار خورده‌اند:
    · NousResearch/hermes-agent #41454 (مخزنِ ۲۷۱٬۵۹۱ ستاره) — issue باز، PR #41462
      merge نشده (+۸۵/−۳ در ۳ فایل) و بازبینِ آن صریحاً نوشته: «its detector does not
      actually skip neutral characters» و «needs rendered transcript tests».
    · deepseek-ai/DeepSeek-LLM #82 «Critical RTL/Persian Support Issue — 80M+ Users» — باز از ۲۰۲۵-۱۲-۲۳ با ۰ کامنت.
    · zai-org/feedback #1247 (ZCode Desktop) · moooff/HermitUI PR #1 · Ziroo (dev.to, ۲۰۲۶-۱۰-۱۶)
  ⇒ کلاسِ عیب واقعی و حل‌نشده است؛ آنچه نبود **آزمون** است، نه وصلهٔ کد.

  این ابزار سه چیزی را می‌دهد که در آن گزارش‌ها نام برده شده و موجود نبود:
    ۱. تشخیصِ first-strong مطابقِ UAX #9 (P2/P3) با **ردکردنِ نویسه‌هایِ خنثی** —
       همان چیزی که بازبینِ hermes گفت PR انجامش نمی‌دهد.
    ۲. پین‌کردنِ جزیره‌هایِ کد/نشانی به LTR.
    ۳. نرمال‌سازیِ ورودیِ فارسی (ي→ی، ك→ک، ١٢٣→۱۲۳، نیم‌فاصله) که Ziroo گفت
       «Search, shopping queries and caching all fail silently unless input is normalized».
    ۴. سنجشِ ریسکِ «پرشِ جهت هنگامِ streaming».

  ⚠️ مرزِ صداقتِ این ابزار: هیچ مرورگری اجرا نمی‌کند. آنچه می‌سنجد **الگوریتمِ تصمیمِ جهت**
     است (همان که `dir="auto"` در مرورگر پیاده می‌کند)، نه پیکسلِ رندرشده. هر گزارشی که با
     این ابزار ساخته شود باید همین خط را داشته باشد.

کاربرد:
    python3 tools/bidi_harness.py --selftest          # آزمونِ برچسب‌خورده، recall چاپ می‌شود
    python3 tools/bidi_harness.py --json FILE.json    # سنجشِ یک رشته/فهرست از پیام‌ها
    echo "..." | python3 tools/bidi_harness.py --stdin
"""
import json
import pathlib
import sys
import unicodedata

# ── ۱) first-strong مطابقِ UAX #9 ──────────────────────────────────────────
# P2: نخستین نویسهٔ نوعِ L، AL یا R را پیدا کن؛ هر نویسهٔ دیگری (از جمله EN، AN،
#     ES، CS، ET، ON، WS، BN، N، S، B و NSM) **رد** می‌شود.
# P3: اگر AL یا R بود ⇒ پاراگراف راست‌به‌چپ؛ اگر L بود ⇒ چپ‌به‌راست؛ اگر هیچ نبود
#     ⇒ جهتِ پیش‌فرض (معمولاً ltr).
STRONG = ("L", "R", "AL")


def first_strong(text):
    """(direction, index, char, skipped) — direction ∈ {'rtl','ltr','neutral'}."""
    skipped = 0
    for i, ch in enumerate(text):
        cls = unicodedata.bidirectional(ch)
        if cls in STRONG:
            return ("rtl" if cls in ("R", "AL") else "ltr", i, ch, skipped)
        skipped += 1
    return ("neutral", -1, "", skipped)


def paragraph_dir(text, default="ltr"):
    d, _, _, _ = first_strong(text)
    return default if d == "neutral" else d


# ── ۲) جزیره‌هایِ کد و نشانی — همیشه LTR ──────────────────────────────────
CODE_HINTS = ("```", "<code", "<pre", "http://", "https://", "www.", "def ", "import ",
              "function ", "const ", "SELECT ", "npm ", "pip ", "/v1/", "@/")


def code_island_risk(text):
    """اگر پیامی جزیرهٔ کد/نشانی دارد، جهتِ کلِ پیام نباید آن را بشکند."""
    hits = [h for h in CODE_HINTS if h in text]
    if not hits:
        return None
    d = paragraph_dir(text)
    return {
        "direction_of_paragraph": d,
        "code_markers_found": hits[:6],
        "verdict": ("⚠️ بلوکِ کد/نشانی داخلِ پاراگرافِ راست‌به‌چپ است ⇒ باید با "
                    "`unicode-bidi: plaintext` و پینِ `direction:ltr` رویِ خودِ بلوک جدا شود"
                    if d == "rtl" else
                    "✅ جهتِ پاراگراف چپ‌به‌راست است؛ بلوکِ کد نیاز به پینِ جدا ندارد"),
    }


# ── ۳) نرمال‌سازیِ ورودیِ فارسی ────────────────────────────────────────────
AR2FA = {
    "\u064a": "\u06cc",   # ARABIC LETTER YEH  → FARSI YEH   (ي → ی)
    "\u0643": "\u06a9",   # ARABIC LETTER KAF  → KEHEH       (ك → ک)
    "\u0624": "\u0648",   # WAW HAMZA → plain WAW (اغلب در تایپِ عربیِ اشتباه)
    "\u0629": "\u0647",   # TEH MARBUTA → HEH
}
DIGIT_MAP = {**{chr(0x0660 + i): chr(0x06F0 + i) for i in range(10)},   # ٠-٩ → ۰-۹
             **{chr(0x0030 + i): chr(0x06F0 + i) for i in range(10)}}   # 0-9 → ۰-۹
ZWNJ = "\u200c"
# واژه‌هایِ مرکبی که با فاصلهٔ معمولی ماشین‌تایپ‌شده‌اند و باید نیم‌فاصله بگیرند
COMPOUND_PREFIX = ("می", "نمی")
COMPOUND_SUFFIX = ("ها", "های", "تر", "ترین", "ای", "ام", "ات", "اش", "مان", "تان", "شان")


def normalize_persian(text):
    """(متنِ نرمال‌شده، فهرستِ تغییرات) — هر تغییر با دلیلِ صریح."""
    out, changes = [], []
    for ch in text:
        if ch in AR2FA:
            out.append(AR2FA[ch])
            changes.append(f"ي/ك/ؤ/ة عربی → فارسی: {ch!r} → {AR2FA[ch]!r}")
        else:
            out.append(ch)
    s = "".join(out)
    for a, b in DIGIT_MAP.items():
        if a in s and a != b:
            s = s.replace(a, b)
            changes.append(f"رقم → فارسی: {a!r} → {b!r}")
    # نیم‌فاصله برایِ پیشوند/پسوندِ چسبیده با فاصلهٔ معمولی
    for p in COMPOUND_PREFIX:
        for w in ("شود", "شوند", "کرد", "کنم", "کنی", "کند", "کنیم", "کنید", "توان", "خواه", "رود", "دهد"):
            bad, good = f"{p} {w}", f"{p}{ZWNJ}{w}"
            if bad in s:
                s = s.replace(bad, good)
                changes.append(f"نیم‌فاصله: «{bad}» → «{good}»")
    for suf in ("ها", "های"):
        bad = f" {suf}"
        if bad in s:
            s = s.replace(bad, f"{ZWNJ}{suf}")
            changes.append(f"نیم‌فاصلهٔ جمع: « {suf}» → «{ZWNJ}{suf}»")
    return s, changes


def arabic_letters(text):
    return sorted({ch for ch in text if ch in ("\u064a", "\u0643", "\u0624", "\u0629")})


def digits_present(text):
    kinds = set()
    for ch in text:
        o = ord(ch)
        if 0x0030 <= o <= 0x0039:
            kinds.add("latin")
        elif 0x0660 <= o <= 0x0669:
            kinds.add("arabic-indic")
        elif 0x06F0 <= o <= 0x06F9:
            kinds.add("persian")
    return sorted(kinds)


# ── ۴) ریسکِ پرشِ جهت هنگامِ streaming ─────────────────────────────────────
def streaming_jump_risk(text):
    """
    مشکلِ Ziroo: «LLM output arrives token by token. A line that begins with an English
    word may be rendered LTR until the Persian text arrives, then jump.»
    ⇒ سنجش: آیا هیچ پیشوندِ واقعیِ این متن جهتِ متفاوتی با متنِ کامل دارد؟
    """
    full = paragraph_dir(text)
    flips, first_flip_at = 0, None
    for n in range(1, len(text) + 1):
        d = paragraph_dir(text[:n])
        if d != full:
            flips += 1
            if first_flip_at is None:
                first_flip_at = n
    return {
        "final_direction": full,
        "prefix_states_that_differ": flips,
        "first_divergence_at_char": first_flip_at,
        "verdict": ("⚠️ جهت در میانهٔ streaming عوض می‌شود ⇒ رندرِ token-by-token می‌پرد؛ "
                    "نیاز به `unicode-bidi: plaintext` رویِ هر پاراگراف"
                    if flips else "✅ هیچ پیشوندی جهتِ متفاوتی ندارد ⇒ پرشِ رندر رخ نمی‌دهد"),
    }


# ── ۵) آزمونِ برچسب‌خورده ──────────────────────────────────────────────────
# قاعدهٔ ایستادهٔ خودمان: الگویی که از حافظه نوشته شود recall صفر می‌گیرد؛ پس هر
# تشخیص با دادهٔ برچسب‌خورده اعتبارسنجی می‌شود و نتیجه چاپ می‌گردد.
SELFTEST = [
    # (متن, جهتِ موردِ انتظار)
    ("سلام دنیا", "rtl"),
    ("خدماتِ دندانپزشکی به فارسی", "rtl"),
    ("Hello دنیا", "ltr"),                       # نخستین نویسهٔ قوی L است
    ("1. سلام", "rtl"),                          # رقم EN رد می‌شود
    ("  سلام", "rtl"),                           # WS رد می‌شود
    ("(سلام)", "rtl"),                           # ON رد می‌شود
    ("«سلام»", "rtl"),                           # نشانهٔ نقل ON رد می‌شود
    ("۱۲۳ سلام", "rtl"),                         # رقمِ فارسی EN رد می‌شود
    ("١٢٣ سلام", "rtl"),                         # رقمِ عربی AN رد می‌شود
    ("$5,947 قسطِ ماهانه", "rtl"),                # ET/CS/EN همه رد می‌شوند
    ("\u200eسلام", "ltr"),                       # LRM خودش کلاسِ L دارد ⇒ قوی است
    ("مرحباً", "rtl"),                           # AL
    ("שלום", "rtl"),                             # R
    ("Hello world", "ltr"),
    ("123 456", "neutral"),                      # هیچ نویسهٔ قوی‌ای نیست
    ("", "neutral"),
]
NORM_TESTS = [
    ("علي", "علی"),
    ("كتاب", "کتاب"),
    ("١٢٣", "۱۲۳"),
    ("می شود", f"می{ZWNJ}شود"),
    ("کتاب ها", f"کتاب{ZWNJ}ها"),
]


def selftest():
    print("═" * 78)
    print("  خودآزمونِ bidi_harness.py — تشخیصِ first-strong (UAX #9 P2/P3)")
    print("═" * 78)
    ok = fail = 0
    for text, want in SELFTEST:
        got = paragraph_dir(text, default="neutral")
        good = got == want
        ok += good
        fail += not good
        mark = "✅" if good else "⛔"
        show = text if text else "<خالی>"
        print(f"  {mark} «{show[:34]:34}» انتظار={want:8} به‌دست‌آمد={got}")
    n = len(SELFTEST)
    print("─" * 78)
    print(f"  تشخیصِ جهت: {ok}/{n} درست ⇒ recall = {100*ok/n:.0f}% · ⛔ {fail} خطا")

    print("─" * 78)
    print("  نرمال‌سازیِ ورودیِ فارسی")
    nok = 0
    for src, want in NORM_TESTS:
        got, _ = normalize_persian(src)
        good = got == want
        nok += good
        print(f"  {'✅' if good else '⛔'} «{src}» → «{got}»  (انتظار «{want}»)")
    print(f"  نرمال‌سازی: {nok}/{len(NORM_TESTS)} درست")
    print("─" * 78)
    ci = code_island_risk("سلام، این کد را ببین: ```python\nprint('hi')```")
    print("  جزیرهٔ کد:", ci["verdict"] if ci else "—")
    sj = streaming_jump_risk("Hello دنیا، این یک پاسخِ فارسی است")
    print(f"  پرشِ streaming: {sj['verdict']} (پیشوندهایِ واگرا: {sj['prefix_states_that_differ']}"
          f" · نخستین واگرایی: نویسهٔ {sj['first_divergence_at_char']})")
    print("═" * 78)
    return 0 if (fail == 0 and nok == len(NORM_TESTS)) else 1


def analyse(text):
    n, changes = normalize_persian(text)
    d, idx, ch, skipped = first_strong(text)
    return {
        "text_length": len(text),
        "paragraph_direction": paragraph_dir(text),
        "first_strong": {"char": ch, "index": idx, "bidi_class":
                         unicodedata.bidirectional(ch) if ch else None,
                         "neutral_chars_skipped": skipped},
        "code_island": code_island_risk(text),
        "streaming_jump": streaming_jump_risk(text),
        "persian_input": {
            "arabic_letters_found": arabic_letters(text),
            "digit_systems_found": digits_present(text),
            "normalization_changes": len(changes),
            "normalized_sample": n[:80],
        },
        "limitation": ("هیچ مرورگری اجرا نشده است: آنچه سنجیده شد الگوریتمِ تصمیمِ جهت است "
                       "(همان که dir=\"auto\" پیاده می‌کند)، نه پیکسلِ رندرشده."),
    }


def main():
    args = sys.argv[1:]
    if not args or "--selftest" in args:
        return selftest()
    if "--stdin" in args:
        print(json.dumps(analyse(sys.stdin.read()), ensure_ascii=False, indent=1))
        return 0
    if "--json" in args:
        f = pathlib.Path(args[args.index("--json") + 1])
        data = json.loads(f.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else [data]
        for i, it in enumerate(items):
            s = it if isinstance(it, str) else str(it.get("text", ""))
            print(f"\n──── پیامِ {i+1} ────")
            print(json.dumps(analyse(s), ensure_ascii=False, indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())

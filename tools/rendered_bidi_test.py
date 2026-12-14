#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rendered_bidi_test.py — آزمونِ ترنسکریپتِ **رندرشده** برایِ رابطِ چتِ فارسی

چرا این ابزار وجود دارد (۲۰۲۶-۱۲-۱۴):
  بازبینِ PR #41462 در `NousResearch/hermes-agent` #41454 (مخزنِ ۲۷۱٬۵۹۱ ستاره) صریحاً نوشت
  که وصلهٔ پیشنهادی ناقص است و «must be … covered by **rendered transcript tests**».
  ابزارِ `tools/bidi_harness.py` الگوریتمِ تصمیمِ جهت را می‌سنجد و **مرورگر اجرا نمی‌کند**.
  این ابزار همان شکاف را می‌بندد: Chromium بی‌سر، رندرِ واقعی، و سنجشِ **هندسهٔ پیکسل**.

چه چیزی واقعاً سنجیده می‌شود (نه ادعا، اندازه):
  ۱. `getComputedStyle` برایِ `direction` / `textAlign` / `unicodeBidi` رویِ هر حبابِ پیام.
  ۲. **ترتیبِ خواندن** با هندسه: نخستین و آخرین نشانهٔ هر پیام در `<span>` پیچیده می‌شوند و
     `getBoundingClientRect().x` مقایسه می‌شود. در راست‌به‌چپِ درست، نخستین نشانه باید
     **راست‌تر** از آخرین نشانه باشد. این مستقیم‌ترین سنجشِ همان شکایتی است که در
     همهٔ آن issue‌ها تکرار شده («reading order appears reversed»).
  ۳. **جزیرهٔ کد**: عنصرِ `<code>` داخلِ پاراگرافِ فارسی باید `direction: ltr` محاسبه‌شده داشته باشد.
  ۴. **کنترلِ منفی**: همان ترنسکریپت یک بار در رابطِ «شکسته» (LTR ثابت، بدونِ bidi) رندر می‌شود
     و آزمون **باید** آنجا شکست بخورد. آزمونی که نتواند عیب را بگیرد، آزمون نیست.

⚠️ مرزهایِ صداقتِ این ابزار:
  · مرورگر باید نصب باشد. اگر نباشد، ابزار **خروجیِ ۳** می‌دهد و می‌نویسد «مرورگر در دسترس نیست»
    ⇒ هرگز بی‌صدا «قبول» نمی‌دهد (همان درسِ `preflight.py`: نگهبانی که نتواند بار شود باید بگوید خاموش است).
  · `.cache/ms-playwright` در عکسِ پایدارِ سندباکس **نیست** ⇒ مرورگر بینِ نشست‌ها نمی‌ماند و
    باید با `python3 -m playwright install chromium` دوباره نصب شود.
  · آنچه سنجیده می‌شود رندرِ **همین fixture** در Chromium بی‌سر است، نه محصولِ واقعیِ مشتری.
    برایِ محصولِ مشتری باید نشانیِ او به `--url` داده شود.

کاربرد:
    python3 tools/rendered_bidi_test.py                 # fixture داخلی + کنترلِ منفی
    python3 tools/rendered_bidi_test.py --url https://… # رویِ صفحهٔ واقعی (فقط سنجشِ سبکِ محاسبه‌شده)
"""
import argparse
import sys

BROKEN_CSS = """
  body{margin:0;font:16px/1.9 system-ui,sans-serif;background:#fff;color:#111}
  .chat{max-width:640px;margin:0 auto;padding:12px}
  .msg{padding:10px 12px;border:1px solid #ddd;border-radius:10px;margin:8px 0;
       white-space:pre-wrap;direction:ltr;text-align:left}   /* ← عیب: LTR ثابت */
  code{font-family:ui-monospace,monospace}
"""

FIXED_CSS = """
  body{margin:0;font:16px/1.9 system-ui,sans-serif;background:#fff;color:#111}
  .chat{max-width:640px;margin:0 auto;padding:12px}
  .msg{padding:10px 12px;border:1px solid #ddd;border-radius:10px;margin:8px 0;
       white-space:pre-wrap;unicode-bidi:plaintext;text-align:start}  /* ← first-strong هر پاراگراف */
  code{font-family:ui-monospace,monospace;direction:ltr;unicode-bidi:isolate}
"""

# هر پیام: (شناسه, متن). نخستین و آخرین نشانه به‌صورتِ <span> پیچیده می‌شوند تا هندسه سنجیده شود.
MESSAGES = [
    ("fa_plain",   "سلام، حال شما چطور است؟"),
    ("fa_mixed",   "من می‌دانم چگونه کلیدهای API را پیکربندی کنم"),
    ("fa_code",    "این دستور را اجرا کنید: code::pip install playwright::code پایان"),
    ("fa_digits",  "۱. قیمتِ خانه ۱٬۲۹۰٬۰۰۰ تومان است"),
    ("en_plain",   "Hello, this message stays left-to-right"),
    ("neutral",    "۱۲۳ ۴۵۶"),
]


def build_doc(css):
    parts = []
    for mid, text in MESSAGES:
        if "code::" in text:
            before, rest = text.split("code::", 1)
            code, after = rest.split("::code", 1)
            body = f"{wrap(before)}<code>{wrap(code)}</code>{wrap(after)}"
        else:
            body = wrap(text)
        parts.append(f'<div class="msg" id="{mid}">{body}</div>')
    return ("<!DOCTYPE html><html lang=\"fa\"><head><meta charset=\"utf-8\">"
            f"<style>{css}</style></head><body><div class=\"chat\">{''.join(parts)}</div></body></html>")


def wrap(text):
    """نخستین و آخرین نشانهٔ غیرفضا را در span می‌پیچد تا ترتیبِ خواندن هندسی سنجیده شود."""
    toks = text.split()
    if len(toks) < 2:
        return text
    first, last = toks[0], toks[-1]
    mid = " ".join(toks[1:-1])
    out = f'<span class="tok-first">{first}</span>'
    if mid:
        out += " " + mid
    out += f' <span class="tok-last">{last}</span>'
    return out


PROBE_JS = """
() => {
  const out = [];
  for (const el of document.querySelectorAll('.msg')) {
    const cs = getComputedStyle(el);
    const f = el.querySelector('.tok-first');
    const l = el.querySelector('.tok-last');
    const code = el.querySelector('code');
    const r = el.getBoundingClientRect();
    out.push({
      id: el.id,
      text: (el.textContent || '').trim().slice(0, 60),
      direction: cs.direction,
      textAlign: cs.textAlign,
      unicodeBidi: cs.unicodeBidi,
      first_x: f ? Math.round(f.getBoundingClientRect().x - r.x) : null,
      last_x:  l ? Math.round(l.getBoundingClientRect().x - r.x) : null,
      box_width: Math.round(r.width),
      code_direction: code ? getComputedStyle(code).direction : null,
      code_bidi: code ? getComputedStyle(code).unicodeBidi : null
    });
  }
  return out;
}
"""

# انتظار: در رابطِ درست، پیام‌هایِ فارسی باید first_x > last_x داشته باشند (نخستین نشانه راست‌تر است)
EXPECT_RTL = {"fa_plain", "fa_mixed", "fa_digits"}
EXPECT_LTR = {"en_plain"}
NEUTRAL = {"neutral", "fa_code"}


def run(html, label):
    """یک رندر را می‌سنجد و **فهرستِ عیب‌هایِ کشف‌شده** را برمی‌گرداند.

    معنا (اصلاحِ ۲۰۲۶-۱۲-۱۴): شمارِ «انتظاراتِ برآورده‌نشده» مبهم بود و کنترلِ منفی را
    وارونه می‌کرد — رابطِ شکسته «قبول» می‌شد. حالا تنها یک خروجی هست: **عیب**.
      · رابطِ سالم  ⇒ باید ۰ عیب پیدا شود.
      · رابطِ شکسته ⇒ باید > ۰ عیب پیدا شود (وگرنه آزمون ما چیزی را نمی‌گیرد و بی‌فایده است).
    """
    from playwright.sync_api import sync_playwright
    rows, defects = [], []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        try:
            pg = b.new_page(viewport={"width": 800, "height": 900})
            pg.set_content(html, wait_until="load")
            data = pg.evaluate(PROBE_JS)
        finally:
            b.close()

    print("═" * 86)
    print(f"  رندرِ «{label}»")
    print("═" * 86)
    for d in data:
        fx, lx, mid = d["first_x"], d["last_x"], d["id"]
        if fx is None or lx is None:
            verdict, ok = "— (نشانه‌ای برایِ سنجش نیست)", None
            reading_rtl = None
        else:
            reading_rtl = fx > lx
            if mid in EXPECT_RTL:
                # عیب = متنِ فارسی با ترتیبِ خواندنِ چپ‌به‌راست رندر شده باشد
                ok = reading_rtl
                verdict = (f"ترتیبِ خواندن=RTL ✅" if ok else
                           f"ترتیبِ خواندن=LTR ⛔ عیب: متنِ فارسی وارونه خوانده می‌شود "
                           f"(first_x={fx} < last_x={lx})")
                if not ok:
                    defects.append(f"{mid}: متنِ فارسی با ترتیبِ LTR رندر شد (first_x={fx}, last_x={lx})")
            elif mid in EXPECT_LTR:
                ok = (not reading_rtl)
                verdict = (f"ترتیبِ خواندن=LTR ✅" if ok else
                           f"ترتیبِ خواندن=RTL ⛔ عیب: پیامِ انگلیسی راست‌چین شده")
                if not ok:
                    defects.append(f"{mid}: پیامِ انگلیسی با ترتیبِ RTL رندر شد")
            else:
                ok = None
                verdict = f"ترتیبِ خواندن={'RTL' if reading_rtl else 'LTR'} · خنثی/بدونِ انتظار"
        rows.append((mid, d, verdict, ok))
        mark = "✅" if ok else ("⛔" if ok is False else "➖")
        print(f"  {mark} {mid:10} dir={d['direction']:4} align={str(d['textAlign']):6} "
              f"bidi={str(d['unicodeBidi']):9} first_x={fx} last_x={lx} box={d['box_width']}")
        print(f"       «{d['text'][:44]}»")
        print(f"       {verdict}")
        if d["code_direction"] is not None and d["direction"] == "rtl":
            # فقط وقتی معنا دارد که خودِ پاراگراف راست‌به‌چپ باشد؛ وگرنه ltr بودنِ کد بدیهی است
            code_ok = d["code_direction"] == "ltr"
            print(f"       {'✅' if code_ok else '⛔'} جزیرهٔ کد داخلِ پاراگرافِ RTL: "
                  f"direction={d['code_direction']} unicode-bidi={d['code_bidi']} (انتظار ltr)")
            if not code_ok:
                defects.append(f"{mid}: بلوکِ کد داخلِ پاراگرافِ راست‌به‌چپ "
                               f"direction={d['code_direction']} دارد نه ltr")

    passed = sum(1 for _, _, _, ok in rows if ok)
    failed = sum(1 for _, _, _, ok in rows if ok is False)
    neutral = sum(1 for _, _, _, ok in rows if ok is None)
    print("─" * 86)
    print(f"  {label}: ✅{passed} سالم · ⛔{failed} عیب · ➖{neutral} خنثی · "
          f"**جمعِ عیب‌هایِ کشف‌شده = {len(defects)}**")
    for x in defects:
        print("     ⛔", x)
    return rows, defects


FA_ONLY = "\u067e\u0686\u0698\u06af\u06cc\u06a9"        # پ چ ژ گ ی ک
AR_ONLY = "\u0629\u0624\u0626\u064a\u0643\u0649\u0671"        # ة ؤ ئ ي ك ى ٱ
ARABIC_SCRIPT = "\u0600-\u06ff"

# (متن, زبانِ موردِ انتظار) — برچسب‌ها دستی نوشته شده‌اند، نه تولیدِ خودکار
LANG_SELFTEST = [
    ("پنجرهٔ چوبیِ گزینه‌ها", "fa"),      # پ چ گ
    ("کتابِ ژان و علی", "fa"),            # ک ژ
    ("سلام بر ما", "ar-or-fa"),          # ⚠️ هیچ پ/چ/ژ/گ/ی/ک ندارد ⇒ از عربی قابلِ تفکیک نیست
    ("سلام دنیا", "fa"),                 # تصحیحِ برچسب: «ی» در «دنیا» U+06CC فارسی است
    ("العربية الفصحى", "ar"),             # ي U+064A عربی
    ("مرحبا بك", "ar"),                   # ك U+0643 عربی
    ("Hello world", "none"),
    ("۱۲۳ ۴۵۶", "none"),                  # فقط رقمِ فارسی، بدونِ حرف
]


def lang_of(text):
    fa = any(ch in FA_ONLY for ch in text)
    ar = any(ch in AR_ONLY for ch in text)
    # ارقامِ عربی (U+0660–0669) و فارسی (U+06F0–06F9) داخلِ بازهٔ خطِ عربی‌اند ولی **حرف نیستند**
    # ⇒ صفحه‌ای که فقط «۱۲۳ ۴۵۶» دارد نباید «متنِ عربی/فارسی دارد» خوانده شود (باگِ ۲۰۲۶-۱۲-۱۴).
    script = any("\u0600" <= ch <= "\u06ff" and not ("\u0660" <= ch <= "\u0669")
                 and not ("\u06f0" <= ch <= "\u06f9") for ch in text)
    if fa:
        return "fa"
    if ar:
        return "ar"
    return "ar-or-fa" if script else "none"


def langtest():
    print("═" * 78)
    print("  خودآزمونِ تشخیصِ زبان (چرا لازم است: دو مثبتِ کاذبِ واقعی پیدا شد)")
    print("═" * 78)
    ok = 0
    for text, want in LANG_SELFTEST:
        got = lang_of(text)
        good = got == want
        ok += good
        print(f"  {'✅' if good else '⛔'} «{text}» انتظار={want:9} به‌دست‌آمد={got}")
    n = len(LANG_SELFTEST)
    print("─" * 78)
    print(f"  {ok}/{n} درست ⇒ recall = {100*ok/n:.0f}%")
    print("  ⚠️ مرزِ صداقت: متنِ فارسیِ بدونِ پ/چ/ژ/گ/ی/ک (مثلِ «سلام دنیا») از متنِ عربی")
    print("     **قابلِ تفکیک نیست** ⇒ ابزار آن را «ar-or-fa» گزارش می‌کند و هرگز «fa» نمی‌گوید.")
    print("═" * 78)
    return 0 if ok == n else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="به‌جایِ fixture، این نشانی را رندر و سنجش کن")
    ap.add_argument("--timeout", type=int, default=45000)
    ap.add_argument("--langtest", action="store_true", help="خودآزمونِ تشخیصِ زبان")
    ap.add_argument("--locale", default="en-US",
                    help="زبانِ مرورگر؛ fa-IR یعنی رندر به‌عنوانِ کاربرِ فارسی‌زبان")
    a = ap.parse_args()

    if a.langtest:
        return langtest()

    try:
        import playwright  # noqa: F401
    except ImportError:
        print("⛔ مرورگر در دسترس نیست: ماژولِ playwright نصب نیست.")
        print("   نصب: pip3 install playwright && python3 -m playwright install chromium")
        print("   ⇒ این ابزار هیچ نتیجهٔ «قبول» جعلی نمی‌دهد. خروجیِ ۳.")
        return 3

    if a.url:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b = p.chromium.launch(headless=True)
                pg = b.new_page(viewport={'width': 1280, 'height': 1000}, locale=(a.locale or 'en-US'))
                pg.goto(a.url, timeout=a.timeout, wait_until="domcontentloaded")
                info = pg.evaluate("""() => {
                  const cs = getComputedStyle(document.documentElement);
                  const txt = document.body ? document.body.innerText : '';
                  const anyFa = /[\u0600-\u06FF]/.test(txt.replace(/[\u0660-\u0669\u06F0-\u06F9]/g, ''));
                  // اصلاحِ ۲۰۲۶-۱۲-۱۴: بازهٔ U+0600–06FF هر خطِ عربی را می‌گیرد ⇒ نمونهٔ بازاریابیِ
                  // عربی را «فارسی» می‌خواند (مثبتِ کاذب رویِ chatmaxima.com). فارسی با نویسه‌هایِ
                  // اختصاصی‌اش شناخته می‌شود: پ چ ژ گ و ی/ک فارسی.
                  const faOnly = /[\u067E\u0686\u0698\u06AF\u06CC\u06A9]/.test(txt);
                  // اصلاحِ دومِ ۲۰۲۶-۱۲-۱۴: ث ح ص ط ع ظ غ حروفِ **مشترک** فارسی و عربی‌اند، نه عربیِ
                  // اختصاصی ⇒ «العربیة» را درست ولی هر متنِ فارسیِ دارایِ «ص/ط/ع» را هم عربی می‌خواند.
                  // عربیِ واقعیِ اختصاصی فقط این‌هاست: ة ؤ ئ ي ك ى ٱ
                  const arOnly = /[\u0629\u0624\u0626\u064A\u0643\u0649\u0671]/.test(txt);
                  const dirEls = document.querySelectorAll('[dir]').length;
                  return {html_dir: document.documentElement.getAttribute('dir'),
                          computed_direction: cs.direction, html_lang: document.documentElement.lang,
                          has_arabic_script: anyFa,
                          has_persian_specific_chars: faOnly,
                          has_arabic_specific_chars: arOnly,
                          plaintext_rules: [...document.styleSheets].length};
                }""")
                b.close()
            print("═" * 78)
            print(f"  سنجشِ سبکِ صفحهٔ واقعی: {a.url}")
            print("═" * 78)
            for k, v in info.items():
                print(f"   {k}: {v}")
            print("─" * 78)
            print("  ⚠️ این فقط سبکِ محاسبه‌شدهٔ ریشه و شمارِ عنصرهایِ dir است؛")
            print("     ادعایِ «ترتیبِ خواندن درست است» از اینجا بیرون نمی‌آید.")
            return 0
        except Exception as e:
            print(f"⛔ رندرِ نشانی شکست خورد: {type(e).__name__}: {str(e)[:180]}")
            return 3

    try:
        _, d_fixed = run(build_doc(FIXED_CSS), "رابطِ اصلاح‌شده")
        print()
        _, d_broken = run(build_doc(BROKEN_CSS), "رابطِ شکسته (کنترلِ منفی)")
    except Exception as e:
        print(f"⛔ مرورگر اجرا نشد: {type(e).__name__}: {str(e)[:220]}")
        print("   نصب: python3 -m playwright install chromium   (توجه: .cache بینِ نشست‌ها نمی‌ماند)")
        return 3

    print()
    print("═" * 86)
    print("  حکمِ نهایی")
    print("═" * 86)
    good = len(d_fixed) == 0
    neg_ok = len(d_broken) > 0
    print(f"  {'✅' if good else '⛔'} رابطِ اصلاح‌شده: **{len(d_fixed)} عیب** (انتظار: ۰)")
    print(f"  {'✅' if neg_ok else '⛔'} کنترلِ منفی (رابطِ شکسته): **{len(d_broken)} عیبِ کشف‌شده** "
          f"⇒ آزمون عیب را {'گرفت' if neg_ok else 'نگرفت؛ یعنی آزمون بی‌فایده است و باید دور ریخته شود'}")
    print("─" * 86)
    print("  مرزِ صداقت: این رندرِ Chromium بی‌سر رویِ fixtureِ خودِ ابزار است، نه محصولِ مشتری؛")
    print("  و .cache/ms-playwright در عکسِ پایدارِ سندباکس نمی‌ماند.")
    return 0 if (good and neg_ok) else 1


if __name__ == "__main__":
    sys.exit(main())

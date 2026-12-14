/* ═══════════════════════════════════════════════════════════════════
   RTL Localization Audit — Pol Studio
   موتورِ ممیزیِ بومی‌سازیِ فارسی/راست‌به‌چپ — پیاده‌سازیِ JavaScript

   چرا این فایل جداست: گرهٔ Code در n8n نمی‌تواند فایلِ بیرونی را
   require کند، پس `tools/build_workflows.py` بخشِ AUDIT-CORE را
   «عیناً» داخلِ workflow تزریق می‌کند. یعنی کدی که مشتری می‌گیرد
   بایت‌به‌بایت همان کدی است که اینجا تست شده — نه یک رونوشتِ دستی.

   ورودی: رشتهٔ HTML خام (بدونِ اجرایِ جاوااسکریپتِ صفحه)
   خروجی: { measured: {...}, findings: [{sev, title, detail}] }
   ═══════════════════════════════════════════════════════════════════ */

/* ── AUDIT-CORE-START ── */
function auditHtml(html, opts) {
  opts = opts || {};
  const url = opts.url || '';
  const expectBilingual = opts.expectBilingual !== false;
  const t = String(html || '');
  const strip = (s) => s.replace(/<[^>]*>/g, ' ')
                        .replace(/&[a-z#0-9]+;/gi, ' ')
                        .replace(/\s+/g, ' ').trim();

  const body = t.replace(/<script[\s\S]*?<\/script>/gi, ' ')
                .replace(/<style[\s\S]*?<\/style>/gi, ' ');

  // ── زبان و جهت ────────────────────────────────────────────────
  const mLang  = t.match(/<html[^>]*\slang\s*=\s*["']([^"']+)["']/i);
  const lang   = mLang ? mLang[1] : null;
  const dirAttr = /<html[^>]*\sdir\s*=\s*["']\s*rtl/i.test(t) || /\sdir\s*=\s*["']\s*rtl/i.test(t);
  const dirCss  = (t.match(/direction\s*:\s*rtl/gi) || []).length;

  // hreflang: فقط <link rel="alternate"> استاندارد شمرده می‌شود.
  // hreflang رویِ <a> یک سوئیچرِ زبانی است و جایِ اعلامِ استاندارد را نمی‌گیرد.
  const linkAlt = (t.match(/<link[^>]*rel\s*=\s*["'][^"']*alternate[^"']*["'][^>]*hreflang/gi) || []).length
                + (t.match(/<link[^>]*hreflang[^>]*rel\s*=\s*["'][^"']*alternate/gi) || []).length;
  const aHreflang = (t.match(/<a[^>]*hreflang/gi) || []).length;

  // ── محتوایِ فارسی ─────────────────────────────────────────────
  const FA = /[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]/g;
  const fa = (body.match(FA) || []).length;
  const zwnj = (body.match(/\u200C/g) || []).length;
  // نشانهٔ ماشین‌نوشت یا بی‌دقتی: «می باشد» با فاصله به‌جای نیم‌فاصله
  const mtMarkers = (body.match(/می باشد|می شود|می کنند|نمایش داده می شود/g) || []).length;

  // ── سرصفحه ────────────────────────────────────────────────────
  const mTitle = t.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const title = mTitle ? strip(mTitle[1]) : null;
  const mDesc = t.match(/<meta[^>]*name\s*=\s*["']description["'][^>]*content\s*=\s*["']([^"']*)["']/i)
             || t.match(/<meta[^>]*content\s*=\s*["']([^"']*)["'][^>]*name\s*=\s*["']description["']/i);
  const desc = mDesc ? mDesc[1].trim() : null;
  const viewport = /<meta[^>]*name\s*=\s*["']viewport["']/i.test(t);

  // ── تصاویر و پیوندها ──────────────────────────────────────────
  const imgs = t.match(/<img\b[^>]*>/gi) || [];
  const noAlt = imgs.filter((i) => !/\salt\s*=\s*["'][^"']+["']/i.test(i)).length;
  const lazy  = imgs.filter((i) => /loading\s*=\s*["']lazy["']/i.test(i)).length;
  const srcs  = imgs.map((i) => (i.match(/\ssrc\s*=\s*["']([^"']+)["']/i) || [, ''])[1]).filter(Boolean);
  const dupSrc = srcs.length - new Set(srcs).size;
  const hrefs = (t.match(/<a\b[^>]*href\s*=\s*["']([^"']+)["']/gi) || []);
  const tel = hrefs.filter((h) => /href\s*=\s*["']tel:/i.test(h)).length;
  const mailto = hrefs.filter((h) => /href\s*=\s*["']mailto:/i.test(h)).length;
  const insecure = (t.match(/\ssrc\s*=\s*["']http:\/\//gi) || []).length;

  const measured = {
    url, bytes: t.length, lang,
    dir_attr_rtl: dirAttr, dir_css_rtl: dirCss,
    hreflang_link: linkAlt, hreflang_on_a: aHreflang,
    fa_chars: fa, zwnj, mt_markers: mtMarkers,
    title, title_len: title ? title.length : 0,
    meta_desc_len: desc ? desc.length : 0, viewport,
    imgs: imgs.length, imgs_no_alt: noAlt, imgs_lazy: lazy, dup_src: dupSrc,
    links: hrefs.length, tel, mailto, insecure_src: insecure
  };

  // ── یافته‌ها (اولویت: high / mid / low) ───────────────────────
  const f = [];
  const add = (sev, title_, detail) => f.push({ sev, title: title_, detail });

  if (expectBilingual) {
    if (fa > 0 && zwnj === 0) {
      add('high', 'Persian text with zero half-spaces',
        `${fa} Persian characters and 0 zero-width non-joiners (U+200C) on the page. ` +
        `Persian compounds such as «می‌شود» are written with a space instead, which is machine-typed Persian, not typeset Persian.`);
    } else if (fa > 0 && zwnj > 0 && zwnj / fa < 0.004) {
      add('mid', 'Half-space density is very low',
        `${zwnj} ZWNJ over ${fa} Persian characters (ratio ${(zwnj / fa).toFixed(4)}). ` +
        `Well-typeset Persian normally shows a much higher share; a low ratio suggests partial or inconsistent orthography.`);
    }
    if (fa > 0 && lang && !/^fa/i.test(lang)) {
      add('high', 'Page language does not match its content',
        `The page carries ${fa} Persian characters but <html lang> is "${lang}". ` +
        `Screen readers will pronounce Persian with English phonetics and search engines get the wrong language signal.`);
    }
    if (fa > 0 && !dirAttr && dirCss === 0) {
      add('mid', 'Right-to-left direction not declared',
        `Persian text is present but neither dir="rtl" in the HTML nor direction:rtl in this page's own CSS was found. ` +
        `⚠️ External stylesheets were not read, so this is not proof of a left-to-right layout.`);
    }
    if (fa === 0) {
      add('mid', 'No Persian content found',
        `The audit scope was defined by the client as a bilingual Persian/English site, but no Persian character was found ` +
        `in the text of this page when read without executing JavaScript.`);
    }
    if (linkAlt === 0) {
      add('mid', 'No standard alternate-language declaration',
        aHreflang > 0
          ? `No <link rel="alternate" hreflang> tag exists in the head; hreflang appears only on ${aHreflang} <a> language switcher(s), which does not replace the standard declaration.`
          : (fa > 0 ? `The page has Persian content but declares no alternate language version.`
                    : `The audit scope was defined as bilingual, but this page declares no alternate language version.`));
    }
    if (title && !/[\u0600-\u06FF]/.test(title)) {
      add(fa > 0 ? 'mid' : 'low',
        fa > 0 ? 'Title of the Persian page is English-only' : 'Title is English-only',
        `Title "${title.slice(0, 70)}" contains no Persian character.`);
    }
    if (mtMarkers > 0) {
      add('low', 'Machine-typing markers present',
        `${mtMarkers} occurrence(s) of a Persian verb written with a plain space instead of a half-space (for example «می باشد»).`);
    }
  }

  if (noAlt > 0) add(noAlt >= 10 ? 'high' : 'mid', 'Images without alternative text',
    `${noAlt} of ${imgs.length} <img> tags have no non-empty alt attribute.`);
  if (dupSrc > 0) add('low', 'Duplicate image sources',
    `${dupSrc} repeated src value(s) across ${srcs.length} image tags.`);
  if (title && title.length > 60) add('low', 'Title longer than the usual display limit',
    `Title is ${title.length} characters; search results commonly truncate past about 60.`);
  if (!title) add('mid', 'No <title> element found', 'The page has no title in its source.');
  if (desc !== null && (desc.length < 50 || desc.length > 165)) add('low', 'Meta description outside the usual range',
    `Meta description is ${desc.length} characters.`);
  if (desc === null) add('low', 'No meta description found', 'No <meta name="description"> in the source.');
  if (!viewport) add('mid', 'No viewport meta tag', 'Mobile rendering will fall back to a desktop-width viewport.');
  if (insecure > 0) add('mid', 'Insecure sub-resources',
    `${insecure} resource(s) are loaded over http:// on a page that may be served over https.`);

  if (f.length === 0) add('low', 'No finding inside the measured scope',
    'Everything this audit measures was within the expected range for this page.');

  const rank = { high: 0, mid: 1, low: 2 };
  f.sort((a, b) => rank[a.sev] - rank[b.sev]);
  return { measured, findings: f };
}
/* ── AUDIT-CORE-END ── */

/* ═══════════════ آزمونِ مستقل با node (فقط برایِ راستی‌آزمایی) ═══════════════ */
if (typeof require !== 'undefined' && require.main === module) {
  const fs = require('fs');
  const file = process.argv[2];
  const urlArg = process.argv[3] || file;
  if (!file) { console.error('usage: node rtl_audit.js <file.html> [url]'); process.exit(2); }
  const r = auditHtml(fs.readFileSync(file, 'utf8'), { url: urlArg, expectBilingual: true });
  console.log(JSON.stringify(r, null, 1));
}
if (typeof module !== 'undefined') module.exports = { auditHtml };

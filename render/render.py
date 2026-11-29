#!/usr/bin/env python3
"""Render a Daily Shrug carousel (Ink & Shrug brand) to 1080x1350 JPEGs.

Usage: python3 render/render.py posts/YYYY-MM-DD/post.json
Writes slide-01.jpg ... next to post.json. Fails if any slide overflows.

post.json:
{
  "date_label": "Friday 27 November",
  "stories": [
    {"label": "WEATHER", "headline": "...", "body": "...", "signoff": "..."}
  ]
}
The cover leads with stories[0], so put the strongest story first.
Optional per-story keys: headline_px (story slide), cover_headline_px (cover, default 116).
"""

import html
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

W, H = 1080, 1350
FONTS = Path(__file__).resolve().parent / "fonts"
RED, INK, CREAM = "#D93A2B", "#141414", "#F4F1EA"

SHRUG = (
    '<svg width="{w}" height="{h}" viewBox="0 0 120 100" fill="none" stroke="#FFFFFF" '
    'stroke-width="{s}" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="60" cy="38" r="15"/><path d="M32 74 Q60 62 88 74"/>'
    '<path d="M34 73 L18 78 L8 58"/><path d="M86 73 L102 78 L112 58"/></svg>'
)

BASE_CSS = f"""
@font-face {{ font-family: 'DM Serif Display'; src: url('{(FONTS / "DMSerifDisplay-Regular.ttf").as_uri()}'); font-style: normal; }}
@font-face {{ font-family: 'DM Serif Display'; src: url('{(FONTS / "DMSerifDisplay-Italic.ttf").as_uri()}'); font-style: italic; }}
@font-face {{ font-family: 'Inter'; src: url('{(FONTS / "Inter-Variable.ttf").as_uri()}'); font-weight: 100 900; }}
html, body {{ margin: 0; }}
.slide {{ width: {W}px; height: {H}px; box-sizing: border-box; padding: 96px; background: {CREAM}; color: {INK};
  font-family: Inter, sans-serif; display: flex; flex-direction: column; justify-content: space-between; overflow: hidden; }}
.rule {{ height: 2px; background: {INK}; }}
.stack {{ display: flex; flex-direction: column; }}
.serif {{ font-family: 'DM Serif Display', serif; font-weight: 400; }}
.circle {{ border-radius: 50%; background: {RED}; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }}
.row {{ display: flex; justify-content: space-between; align-items: center; }}
"""


def page(inner: str) -> str:
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body><div class='slide' id='s'>{inner}</div></body></html>"


def cover(date_label: str, lead: dict, n: int, total: int) -> str:
    """Cover leads with the day's best headline (stories[0]); the brand sits in the header."""
    e = html.escape
    more = n - 1
    more_line = f"Plus {more} more {'story' if more == 1 else 'stories'}, shrugged." if more else "Shrugged."
    return page(f"""
<div class="stack" style="gap:28px">
  <div class="row"><div style="display:flex;align-items:center;gap:18px">
    <div class="circle" style="width:64px;height:64px">{SHRUG.format(w=46, h=38, s=9)}</div>
    <div style="display:flex;align-items:baseline;gap:10px"><span style="font-size:18px;font-weight:700;letter-spacing:0.28em">THE DAILY</span>
    <span class="serif" style="font-style:italic;font-size:40px">Shrug</span></div></div>
    <span style="font-size:22px;font-weight:700;letter-spacing:0.16em;text-transform:uppercase;color:{RED}">{e(date_label)}</span></div>
  <div class="rule"></div></div>
<div class="stack" style="gap:44px">
  <div style="font-size:26px;font-weight:700;letter-spacing:0.18em;color:{RED}">{e(lead['label'].upper())}</div>
  <h1 class="serif" style="margin:0;font-size:{lead.get('cover_headline_px', 116)}px;line-height:1.02">{e(lead['headline'])}</h1>
  <p class="serif" style="margin:0;font-style:italic;font-size:46px;line-height:1.2;color:#555">{e(more_line)}</p>
</div>
<div class="stack" style="gap:28px"><div class="rule"></div>
  <div class="row" style="font-size:24px;color:#555"><span>Satire · 01 / {total:02d}</span>
  <span style="color:{INK};font-weight:700;font-size:30px">Swipe →</span></div></div>
""")


def story(i: int, total: int, s: dict) -> str:
    e = html.escape
    return page(f"""
<div class="stack" style="gap:28px">
  <div class="row"><div style="display:flex;align-items:center;gap:18px">
    <div class="circle" style="width:64px;height:64px">{SHRUG.format(w=46, h=38, s=9)}</div>
    <div style="display:flex;align-items:baseline;gap:10px"><span style="font-size:18px;font-weight:700;letter-spacing:0.28em">THE DAILY</span>
    <span class="serif" style="font-style:italic;font-size:40px">Shrug</span></div></div>
    <span style="font-size:22px;font-weight:700;letter-spacing:0.12em;color:#555">{i + 1:02d} / {total:02d}</span></div>
  <div class="rule"></div></div>
<div class="stack" style="gap:40px">
  <div style="font-size:24px;font-weight:700;letter-spacing:0.18em;color:{RED}">{i:02d} · {e(s['label'].upper())}</div>
  <h2 class="serif" style="margin:0;font-size:{s.get('headline_px', 86)}px;line-height:1.04">{e(s['headline'])}</h2>
  <p style="margin:0;font-size:33px;line-height:1.5;color:#333">{e(s['body'])}</p></div>
<div class="stack" style="gap:28px"><div class="rule"></div>
  <div class="row"><span class="serif" style="font-style:italic;font-size:34px;color:{RED}">{e(s['signoff'])}</span>
  <span style="font-size:22px;color:#555">Satire</span></div></div>
""")


def main(spec_path: str) -> None:
    spec_file = Path(spec_path).resolve()
    spec = json.loads(spec_file.read_text())
    stories = spec["stories"]
    if not 1 <= len(stories) <= 5:
        sys.exit("need 1-5 stories")
    total = len(stories) + 1
    pages = [cover(spec["date_label"], stories[0], len(stories), total)]
    pages += [story(i, total, s) for i, s in enumerate(stories, start=1)]
    out_dir = spec_file.parent
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        pg = browser.new_page(viewport={"width": W, "height": H})
        tmp = out_dir / "_render.html"  # file:// page so local @font-face files load
        for n, doc in enumerate(pages, start=1):
            tmp.write_text(doc)
            pg.goto(tmp.as_uri(), wait_until="load")
            pg.evaluate("document.fonts.ready")
            bad = pg.evaluate(
                '["400 40px \'DM Serif Display\'", "italic 400 40px \'DM Serif Display\'", "700 40px Inter"].filter(f => !document.fonts.check(f))'
            )
            if bad:
                sys.exit(f"slide {n}: fonts not loaded: {bad}")
            over = pg.evaluate(
                "(() => { const s = document.getElementById('s'); return s.scrollHeight > s.clientHeight || s.scrollWidth > s.clientWidth; })()"
            )
            if over:
                sys.exit(f"slide {n} overflows")
            target = out_dir / f"slide-{n:02d}.jpg"
            pg.locator("#s").screenshot(path=str(target), type="jpeg", quality=92)
            print(target)
        browser.close()
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main(sys.argv[1])

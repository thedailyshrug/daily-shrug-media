#!/usr/bin/env python3
"""Render Daily Shrug Reels (1080x1920 MP4) from the same post.json as the carousel.

Usage:
  python3 render/reel.py posts/YYYY-MM-DD/post.json --story N   # single-story Reel (default use)
  python3 render/reel.py posts/YYYY-MM-DD/post.json             # digest Reel of all stories
  add --music path/to/track.(wav|mp3|m4a) to use a track instead of the generated bed.

Single-story Reel (~6.8 s; changed 27 Dec 2026: average watch is ~4 s, so the follow
prompt is on screen from frame 0 and the end card comes earlier) writes
reel-N.mp4 and reel-N-cover.jpg:
  0.0 s  the headline, large, with its label (no title card: frame 0 is the hook),
         plus a small footer on every story frame: "Follow @the.daily.shrug · one shrug a day"
  +1.5 s the facts (reel_line) and the sign-off appear together under it
  +4.5 s end card: the share line and a follow prompt ("Follow @the.daily.shrug
         for one shrug a day."), with "Satire" in the header
The layout never moves between steps, so each step reads as text appearing. A slow
push-in runs from frame 0. The cover is frame 0 (the headline).

Digest Reel writes reel.mp4 and reel-cover.jpg: each story (5 s) in order, then the
end card. No intro card.

Per-story keys used: label, headline, reel_line (falls back to body), signoff,
optional share_line (end card, e.g. "Send this to someone who still owns a fax machine.").
Without share_line the end card says "Send this to someone who needs to know."
Every frame carries "Satire" in the header.
"""

import argparse
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render as R  # noqa: E402
import musicbed  # noqa: E402

W, H = 1080, 1920
FPS = 30
FADE = 0.3
DEFAULT_SHARE = "Send this to someone who needs to know."
# Reels UI covers roughly the top 220 px and bottom 420 px: keep text inside.
CSS = R.BASE_CSS + f"""
.slide {{ width: {W}px; height: {H}px; padding: 280px 96px 460px; justify-content: center; position: relative; }}
.tag {{ position: absolute; left: 96px; right: 96px; display: flex; justify-content: space-between; align-items: center; }}
.hide {{ visibility: hidden; }}
"""
e = html.escape


def page(inner: str) -> str:
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='slide' id='s'>{inner}</div></body></html>"


def header() -> str:
    return f"""<div class="tag" style="top:180px"><div style="display:flex;align-items:center;gap:16px">
<div class="circle" style="width:56px;height:56px">{R.SHRUG.format(w=40, h=33, s=9)}</div>
<div style="display:flex;align-items:baseline;gap:10px"><span style="font-size:17px;font-weight:700;letter-spacing:0.28em">THE DAILY</span>
<span class="serif" style="font-style:italic;font-size:36px">Shrug</span></div></div>
<span style="font-size:26px;font-weight:700;letter-spacing:0.12em;color:#555">SATIRE</span></div>"""


def footer() -> str:
    return f"""<div class="tag" style="bottom:470px;justify-content:flex-start;font-size:32px;color:#555">Follow&nbsp;<b style="color:{R.INK}">@the.daily.shrug</b>&nbsp;· one shrug a day</div>"""


def story(label: str, s: dict, step: int) -> str:
    """step 1: label + headline; 2: + facts; 3: + sign-off. Hidden parts keep their space."""
    facts = s.get("reel_line") or s["body"]
    px = s.get("reel_headline_px", 106)
    h2 = "" if step >= 2 else " hide"
    h3 = "" if step >= 3 else " hide"
    return page(
        f"""{header()}
<div class="stack" style="gap:48px">
<div style="font-size:30px;font-weight:700;letter-spacing:0.18em;color:{R.RED}">{e(label)}</div>
<h2 class="serif" style="margin:0;font-size:{px}px;line-height:1.03">{e(s['headline'])}</h2>
<p class="{h2.strip()}" style="margin:0;font-size:44px;line-height:1.4;color:#333">{e(facts)}</p>
<div class="{h3.strip()}" style="height:2px;background:{R.INK}"></div>
<div class="serif{h3}" style="font-style:italic;font-size:62px;line-height:1.15;color:{R.RED}">{e(s['signoff'])}</div></div>
{footer()}"""
    )


def end_card(share: str) -> str:
    return page(
        f"""{header()}
<div class="stack" style="gap:52px;margin-top:220px;align-items:flex-start">
<div class="circle" style="width:180px;height:180px">{R.SHRUG.format(w=135, h=112, s=7)}</div>
<h2 class="serif" style="margin:0;font-size:96px;line-height:1.06">{e(share)}</h2>
<p style="margin:0;font-size:44px;line-height:1.4;color:#333">Follow <b style="color:{R.INK}">@the.daily.shrug</b><br>for one shrug a day.</p></div>"""
    )


def build(shots, out_mp4: Path, cover: Path, music_arg) -> float:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        tmp = R.FONTS.parent / "_reel.html"
        pngs = []
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_page(viewport={"width": W, "height": H})
            for n, (doc, _) in enumerate(shots):
                tmp.write_text(doc)
                pg.goto(tmp.as_uri(), wait_until="load")
                pg.evaluate("document.fonts.ready")
                if pg.evaluate(
                    "(() => { const s = document.getElementById('s'); return s.scrollHeight > s.clientHeight; })()"
                ):
                    sys.exit(f"reel shot {n} overflows")
                f = td / f"shot-{n:02d}.png"
                pg.locator("#s").screenshot(path=str(f))
                pngs.append(f)
                if n == 0:
                    pg.locator("#s").screenshot(path=str(cover), type="jpeg", quality=92)
            b.close()
        tmp.unlink(missing_ok=True)

        durs = [d for _, d in shots]
        total = sum(durs) + FADE
        music = Path(music_arg) if music_arg else td / "bed.wav"
        if not music_arg:
            musicbed.write(music, seconds=total + 0.5)

        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for f, d in zip(pngs, durs):
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{d + FADE:.2f}", "-i", str(f)]
        cmd += ["-i", str(music)]
        parts = [f"[{k}:v]scale=1188:-2,format=yuv420p,setsar=1[v{k}]" for k in range(len(durs))]
        for k in range(1, len(durs)):
            src = "v0" if k == 1 else f"x{k - 1}"
            parts.append(
                f"[{src}][v{k}]xfade=transition=fade:duration={FADE}:offset={sum(durs[:k]):.2f}[x{k}]"
            )
        last = "v0" if len(durs) == 1 else f"x{len(durs) - 1}"
        nframes = int(total * FPS)
        # one continuous slow push-in over the whole Reel, moving from frame 0
        parts.append(
            f"[{last}]zoompan=z='1.0+0.045*on/{nframes}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p[vout]"
        )
        a_idx = len(pngs)
        # music at full level from the first frame; short fade out only
        parts.append(f"[{a_idx}:a]atrim=0:{total:.2f},afade=t=out:st={total - 1.0:.2f}:d=1.0[a]")
        cmd += [
            "-filter_complex", ";".join(parts),
            "-map", "[vout]", "-map", "[a]",
            "-t", f"{total:.2f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True)
    return total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--story", type=int, help="1-based story number for a single-story Reel")
    ap.add_argument("--music")
    a = ap.parse_args()
    spec_file = Path(a.spec).resolve()
    spec = json.loads(spec_file.read_text())
    out_dir = spec_file.parent
    stories = spec["stories"]

    if a.story:
        if not 1 <= a.story <= len(stories):
            sys.exit(f"--story must be 1..{len(stories)}")
        s = stories[a.story - 1]
        label = s["label"].upper()
        shots = [(story(label, s, 1), 1.5), (story(label, s, 3), 3.0),
                 (end_card(s.get("share_line") or DEFAULT_SHARE), 2.0)]
        out, cover = out_dir / f"reel-{a.story}.mp4", out_dir / f"reel-{a.story}-cover.jpg"
    else:
        shots = []
        for i, s in enumerate(stories, start=1):
            shots.append((story(f"{i:02d} · {s['label'].upper()}", s, 3), 5.0))
        shots.append((end_card(spec.get("share_line") or DEFAULT_SHARE), 2.0))
        out, cover = out_dir / "reel.mp4", out_dir / "reel-cover.jpg"

    total = build(shots, out, cover, a.music)
    print(out, f"{total:.1f}s")


if __name__ == "__main__":
    main()

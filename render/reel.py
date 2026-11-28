#!/usr/bin/env python3
"""Render a Daily Shrug Reel (1080x1920 MP4) from the same post.json as the carousel.

Usage: python3 render/reel.py posts/YYYY-MM-DD/post.json [--music path/to/track.(wav|mp3|m4a)]
Writes reel.mp4 and reel-cover.jpg next to post.json. Without --music, an original
music bed is generated (render/musicbed.py), so there is nothing to license.

Each story is shown once (6 s): label, headline, the facts, then the sign-off.
Per-story key "reel_line": the facts in one short line (~110 characters); falls back to "body".
Optional top-level "reel_intro": cover subline (default "Today's news, explained to a baffled world.").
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
# Reels UI covers roughly the top 220 px and bottom 420 px: keep text inside.
CSS = R.BASE_CSS + f"""
.slide {{ width: {W}px; height: {H}px; padding: 260px 96px 480px; justify-content: center; gap: 56px; }}
.tag {{ position: absolute; left: 96px; right: 96px; display: flex; justify-content: space-between; align-items: center; }}
"""
e = html.escape


def page(inner: str) -> str:
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body><div class='slide' id='s' style='position:relative'>{inner}</div></body></html>"


def header() -> str:
    return f"""<div class="tag" style="top:180px"><div style="display:flex;align-items:center;gap:18px">
<div class="circle" style="width:64px;height:64px">{R.SHRUG.format(w=46, h=38, s=9)}</div>
<div style="display:flex;align-items:baseline;gap:10px"><span style="font-size:18px;font-weight:700;letter-spacing:0.28em">THE DAILY</span>
<span class="serif" style="font-style:italic;font-size:40px">Shrug</span></div></div>
<span style="font-size:22px;color:#555">Satire</span></div>"""


def intro(date_label: str, subline: str) -> str:
    return page(
        f"""{header()}
<div class="stack" style="gap:44px">
<div style="font-size:26px;font-weight:700;letter-spacing:0.16em;text-transform:uppercase;color:{R.RED}">{e(date_label)}</div>
<div class="circle" style="width:300px;height:300px">{R.SHRUG.format(w=225, h=188, s=7)}</div>
<div class="stack"><div style="font-size:44px;font-weight:700;letter-spacing:0.32em">THE DAILY</div>
<div class="serif" style="font-style:italic;font-size:270px;line-height:0.92">Shrug</div></div>
<p class="serif" style="margin:0;font-size:60px;line-height:1.15">{e(subline)}</p></div>"""
    )


def story(i: int, s: dict) -> str:
    """One shot per story: label, headline, the facts in one line, then the sign-off."""
    facts = s.get("reel_line") or s["body"]
    return page(
        f"""{header()}
<div class="stack" style="gap:44px">
<div style="font-size:28px;font-weight:700;letter-spacing:0.18em;color:{R.RED}">{i:02d} · {e(s['label'].upper())}</div>
<h2 class="serif" style="margin:0;font-size:92px;line-height:1.04">{e(s['headline'])}</h2>
<p style="margin:0;font-size:42px;line-height:1.42;color:#333">{e(facts)}</p>
<div style="height:2px;background:{R.INK}"></div>
<div class="serif" style="font-style:italic;font-size:60px;line-height:1.15;color:{R.RED}">{e(s['signoff'])}</div></div>"""
    )


def outro() -> str:
    return page(
        f"""{header()}
<div class="stack" style="gap:48px;align-items:flex-start">
<div class="circle" style="width:200px;height:200px">{R.SHRUG.format(w=150, h=125, s=7)}</div>
<h2 class="serif" style="margin:0;font-size:110px;line-height:1.04">That's the news.<br><span style="font-style:italic;color:{R.RED}">Shrug.</span></h2>
<p style="margin:0;font-size:44px;line-height:1.4;color:#333">Follow @the.daily.shrug for tomorrow's.</p></div>"""
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--music")
    a = ap.parse_args()
    spec_file = Path(a.spec).resolve()
    spec = json.loads(spec_file.read_text())
    out_dir = spec_file.parent

    # (html, seconds) in order
    shots = [
        (
            intro(
                spec["date_label"],
                spec.get("reel_intro", "Today's news, explained to a baffled world."),
            ),
            3.0,
        )
    ]
    for i, s in enumerate(spec["stories"], start=1):
        shots.append((story(i, s), 6.0))
    shots.append((outro(), 3.0))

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
                    pg.locator("#s").screenshot(
                        path=str(out_dir / "reel-cover.jpg"), type="jpeg", quality=92
                    )
            b.close()
        tmp.unlink(missing_ok=True)

        fade = 0.35
        durs = [d for _, d in shots]
        total = sum(durs) + fade
        music = Path(a.music) if a.music else td / "bed.wav"
        if not a.music:
            musicbed.write(music, seconds=total + 0.5)

        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for f, d in zip(pngs, durs):
            cmd += ["-loop", "1", "-t", f"{d + fade:.2f}", "-i", str(f)]
        cmd += ["-i", str(music)]
        # gentle push-in on every shot, then crossfade chain
        parts = []
        for k, d in enumerate(durs):
            frames = int((d + fade) * 30)
            parts.append(
                f"[{k}:v]scale=1188:-2,zoompan=z='1+0.04*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps=30,format=yuv420p,setsar=1[v{k}]"
            )
        for k in range(1, len(durs)):
            offset = sum(
                durs[:k]
            )  # inputs are d+fade long, so each fade starts at the running sum
            src = "v0" if k == 1 else f"x{k - 1}"
            parts.append(
                f"[{src}][v{k}]xfade=transition=fade:duration={fade}:offset={offset:.2f}[x{k}]"
            )
        last = f"x{len(durs) - 1}"
        a_idx = len(pngs)
        parts.append(
            f"[{a_idx}:a]atrim=0:{total:.2f},afade=t=in:d=0.3,afade=t=out:st={total - 1.5:.2f}:d=1.5[a]"
        )
        cmd += [
            "-filter_complex",
            ";".join(parts),
            "-map",
            f"[{last}]",
            "-map",
            "[a]",
            "-t",
            f"{total:.2f}",
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            str(out_dir / "reel.mp4"),
        ]
        subprocess.run(cmd, check=True)
    print(out_dir / "reel.mp4", f"{total:.1f}s")


if __name__ == "__main__":
    main()

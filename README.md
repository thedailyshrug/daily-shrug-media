# daily-shrug-media

Images for @the.daily.shrug. Satire.

- `render/render.py` turns `posts/YYYY-MM-DD/post.json` into `slide-01.jpg` … (1080×1350, Ink & Shrug brand).
  Run: `python3 render/render.py posts/YYYY-MM-DD/post.json` (needs Playwright and Chrome).
- `render/fonts/`: DM Serif Display and Inter, under the SIL Open Font License (`OFL.txt`).
- `posts/YYYY-MM-DD/`: one folder per post.
- `render/reel.py` makes Reels (1080×1920) from the same post.json, with an original music bed from
  `render/musicbed.py` (nothing to license) unless `--music track.wav` is given.
  - `python3 render/reel.py posts/YYYY-MM-DD/post.json --story N` → `reel-N.mp4` + `reel-N-cover.jpg`:
    one story, ~13 s, opens on the headline (no title card), then facts, sign-off and a share card.
  - Without `--story` → `reel.mp4` + `reel-cover.jpg`: all stories, 5 s each, then the share card.
- The carousel cover leads with `stories[0]`'s headline, so put the strongest story first.

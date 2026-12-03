# Changelog

## 2026-12-03: Kintsugi round (Body Rock, Gojo vs Toji)

Added
- `scripts/cutscan.py`: lists every visible cut in an export (histogram plus pixel difference, local peaks). Finds hidden cuts inside source picks; it caught nine in one rough cut.
- `scripts/winsheet.py`: labelled frame sheets of any time windows across one or more videos (join sheets, frame-by-frame payoff checks, source scouting).
- `scripts/audiocorr.py`: correlates an export's audio with the locked song from sample zero, reporting the best lag and per-4 s windows.
- `scripts/capcheck.py`: checks every caption's start against word timings from a speech JSON and prints only the caption words, never lyric lines.
- `references/seam-motif.md`: the method for a screen-space motif whose states carry the story, with readability rules (dark outline, dark void on blown-out frames, tinted negatives).
- `assets/kintsugi/`: a full edit as code (`edit.json` + `render.py` native 1080p renderer with time maps, eased camera with corner clamp, six grades, motif states, hits, captions; `mix.py` synthesised SFX, local duck, end fade, look-ahead limiter). Includes a payoff alternative switch (`--alt shatter`).

Changed
- SKILL.md, Build the cut: scan the rough export for hidden cuts and fix the in and out points before any effects. Make a join sheet of every cut. A drawn motif can carry control.
- SKILL.md, Lock the creative brief: keep lyric transcripts on disk and print only the caption words used.
- SKILL.md, Verify: dark voids and tinted negatives on blown-out impact frames, outlines for drawn lines, and the sync and caption checks with the new scripts.

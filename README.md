<p align="center">
  <img src="docs/hero.png" alt="anime-edit: a free Claude Code skill for beat-synced anime fight edits" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Claude_Code-skill-9288ff?style=for-the-badge" alt="Claude Code skill">
  <img src="https://img.shields.io/badge/version-2-ffffff?style=for-the-badge" alt="v2">
  <img src="https://img.shields.io/badge/price-free-6ee6a0?style=for-the-badge" alt="free">
  <img src="https://img.shields.io/badge/license-MIT-ff5ca8?style=for-the-badge" alt="MIT">
  <img src="https://img.shields.io/badge/needs-FFmpeg_+_Python-ffc440?style=for-the-badge" alt="FFmpeg and Python">
</p>

<p align="center">
  <b>Give it anime footage and a song. It plans the story, cuts on the beat, grades, ramps and renders,<br>
  then checks the exported video to prove the effects actually show up.</b>
</p>

---

## v2: Opus 5.5 takes the same challenge

Same footage, same song, same skill. This time Claude Opus 5.5 got full creative freedom, worked in review loops, and was allowed to rewrite the skill with what it learned. Its edit is called **Kintsugi**: Toji's blade cracks the picture itself, Gojo mends the crack in gold, and Hollow Purple tears the frame open along that same crack.

<table>
  <tr>
    <th align="center">1. The crack (TAKE A BOW)</th>
    <th align="center">2. Mended in gold (PARTY)</th>
    <th align="center">3. Torn open (the payoff)</th>
  </tr>
  <tr>
    <td><img src="docs/opus-crack.gif" alt="Toji's blade cracks the frame" width="100%"></td>
    <td><img src="docs/opus-gold.gif" alt="Gojo mends the crack in gold" width="100%"></td>
    <td><img src="docs/opus-payoff.gif" alt="Purple tears the frame along the crack" width="100%"></td>
  </tr>
  <tr>
    <td>Toji's slash draws one jagged line across the screen. From here the crack's colour tells you who is winning.</td>
    <td>Gojo laughs, healed. The crack fills with gold and the two halves close.</td>
    <td>The biggest hit tears the frame open along the line drawn at 7.8 s, then holds on the consequence.</td>
  </tr>
</table>

▶️ **[Watch the full 37.6 s edit](docs/opus-kintsugi.mp4)** · 18 shots, 17 cuts, never two cuts within 1.27 s · 22 one-word captions, each within 0.11 s of the sung word · audio matches the song from sample zero (correlation 0.978).

The complete edit is in [`assets/kintsugi/`](assets/kintsugi/) as code: the edit list, the 1080p renderer and the sound mixer. Re-render it with your own clips.

### What's new in v2

| Added | What it does |
|---|---|
| `scripts/cutscan.py` | Finds every visible cut in an export, including cuts hidden inside your source picks (it caught nine in Opus's first rough cut). |
| `scripts/winsheet.py` | Labelled frame sheets of any time window, for checking joins and payoffs frame by frame. |
| `scripts/audiocorr.py` | Proves the export's audio still lines up with the song from sample zero. |
| `scripts/capcheck.py` | Checks every caption against the sung word timings. |
| `references/seam-motif.md` | How to build one drawn motif whose states carry the whole story. |
| `assets/kintsugi/` | The full Opus edit as code, with a switchable alternate payoff (`--alt shatter`). |

Full list in [CHANGELOG.md](CHANGELOG.md).

---

## Round 1: three AIs, one prompt, one skill

We gave three AI models the **exact same prompt**, the same Gojo vs Toji footage, the same song and this skill. Nothing else:

> *"Use all available tools to make the best anime edit."*

<table>
  <tr>
    <th align="center">🥇 Astra 6.2</th>
    <th align="center">Sol 6.2</th>
    <th align="center">Terra 6.1</th>
  </tr>
  <tr>
    <td><img src="docs/astra.gif" alt="Astra's edit" width="100%"></td>
    <td><img src="docs/sol.gif" alt="Sol's edit" width="100%"></td>
    <td><img src="docs/terra.gif" alt="Terra's edit" width="100%"></td>
  </tr>
  <tr>
    <td>Turned Gojo's eye into a <b>spinning record</b> and brought it back at the hit. The one that made us replay it.</td>
    <td>The <b>easiest fight to follow</b>. You always know where the hit is.</td>
    <td>Sent back for longer scenes and a new song. Its <b>lyrics land right on Gojo</b>.</td>
  </tr>
</table>

Honest verdict: all three edits have things to improve, but none of them are bad. That's a free skill, a one-line prompt and no human editing.

---

## How it works

<p align="center"><img src="docs/pipeline.png" alt="The seven-step pipeline" width="100%"></p>

Most "AI edits" pile effects on random clips. This skill goes the other way: **the story comes first and every effect has to earn its place.**

1. **Song first.** `kickgrid.py` fits a beat grid to the real drum attacks at 1 ms resolution and marks every drop and bass entry.
2. **Five story beats.** Before touching footage, the skill plans a hook, where the fighters are, who takes control, the reversal and the consequence.
3. **Read the footage.** `scan_clips.py` and `shots.py` log what actually happens in each clip: the action, how big the shot is, which way the characters are looking.
4. **Edit list.** Every cut, speed ramp, grade and caption is written as JSON on the beat grid, so the cut is editable and repeatable.
5. **Grade and motion.** A colour arc across the fight, eased camera moves with no black corners, speed ramps inside a shot, and one-word lyric captions only when someone is actually singing.
6. **Render.** A quick preview first, then the full-size export.
7. **Prove it.** `synccheck.py` and `check.py` measure the **exported file**: are the cuts on the beat, did the colour really change, does the action still read? A grade in JSON is only a plan.

---

## Cuts that land on the kick

<p align="center"><img src="docs/beat-sync.png" alt="Sol's hard cuts against the fitted beat grid" width="100%"></p>

The waveform is the actual song. Blue lines are the beat grid the skill fitted at 118.4 BPM. Pink lines are the hard cuts Sol made, found by scene detection on the finished video: **12 ms and 16 ms from the beat**, both under one frame at 30 fps.

<details>
<summary><b>See the raw <code>kickgrid.py</code> output</b></summary>
<br>
<img src="docs/kickgrid-output.png" alt="kickgrid.py plot: drum attacks vs grid" width="100%">

Top: onset strength (green) and the low-end kick and 808 energy (red), drawn against the fitted grid. Bottom: how far each strong attack sits from the grid in milliseconds. Green bars are inside one frame.
</details>

---

## What it does to the picture

<p align="center"><img src="docs/effects.png" alt="Six techniques from the three edits" width="100%"></p>

The rules behind those frames, straight from the skill:

| Rule | Why |
|---|---|
| **Pick one image the viewer should remember** | Set it up early, change what it means during the fight, pay it off at the end. Astra's record is exactly this. |
| **Each story phase gets its own light** | A colour arc tells you who is winning even with the sound off. |
| **Save the biggest contrast for the payoff** | If every shot is maxed out, nothing hits. |
| **Captions only for real words** | Sung lyrics or spoken lines, one word at a time, kept off faces and hands. No fake labels like "BLIND" or "HUNT" standing in for editing. |
| **Music stays in front** | Whooshes sit at least 6 dB under the song; the loudest sound goes on the biggest visible hit. |
| **Mute test** | Play the key action with no sound and no text. You should still see who acts, what connects and what changes. |

---

## Install

```bash
git clone https://github.com/lazyboy1234/anime-edit-v2 ~/.claude/skills/anime-edit
```

That's it. Claude Code picks up the skill automatically. Then open Claude Code in a folder with your clips and a song and say:

```text
Use all available tools to make the best anime edit.
```

or be specific:

```text
Make a 9:16 Gojo vs Toji edit to song.mp3, 0:42 to 1:05. Purple payoff on the drop.
```

### What you need

| Tool | Used for | Required? |
|---|---|---|
| [FFmpeg](https://ffmpeg.org/) | decoding, grading, rendering | yes |
| Python 3.10+ with [uv](https://docs.astral.sh/uv/) | every script (`uv run` installs the packages) | yes |
| `numpy` `scipy` `soundfile` `pillow` `opencv-python` | analysis and rendering | yes (via uv) |
| `librosa` `matplotlib` | beat maps and plots | for `beatmap.py` / `kickgrid.py --plot` |
| Node + [Playwright](https://playwright.dev/) | drawn SVG motion over footage (`scripts/vector/`) | optional |
| isnet-anime ONNX model | subject masks in `shots.py` | optional |
| EffectCraft CLI | editable grade-motion projects (`gm.py`); the card also has a plain FFmpeg route | optional |

**Bring your own** footage, songs and sound effects. The SFX library used in our edits is not included; point `sfx_root` in the edit list at your own folder.

---

## What's inside

```text
anime-edit/
├── SKILL.md                  ← the instructions Claude follows
├── references/
│   ├── creative-direction.md ← framing, sound, effect patterns, a full case study
│   ├── effects.md            ← ink, bloom, light leaks, echoes, controlled camera
│   ├── edl-schema.md         ← the JSON edit-list format
│   ├── creative-plan.md      ← captions + timed colour events compiler
│   ├── motion.md             ← camera motion tied to story and kicks
│   ├── recipe.md             ← numbers measured from popular reference edits
│   ├── contest-mode.md       ← running a fair multi-model contest
│   └── sfx-library.md        ← how to organise and level sound effects
├── scripts/
│   ├── kickgrid.py beatmap.py          ← beat grid and tempo
│   ├── cutscan.py winsheet.py audiocorr.py capcheck.py ← v2 checks
│   ├── scan_clips.py shots.py sheet.py ← read the footage
│   ├── creative_plan.py render_edl.py  ← plan and render
│   ├── synccheck.py check.py motioncheck.py artcheck.py ← verify the export
│   ├── grade-motion/  ramps/  tracked-camera/  vector/  ← advanced motion and grading
└── assets/                   ← worked examples (incl. kintsugi/) and the anime face detector
```

---

## Credits

- Anime face detection: [`lbpcascade_animeface`](https://github.com/nagadomi/lbpcascade_animeface) by nagadomi (MIT).
- Footage in the demo images: *Jujutsu Kaisen* (Gege Akutami / MAPPA). Music in the contest: "Body Rock" (Astra, Sol, Opus) and "On & On" by Cartoon ft. Daniel Levi, NoCopyrightSounds (Terra).
- Built and tested on the **Mr Super** channel on YouTube ([@mrsuper.claude](https://www.youtube.com/@mrsuper.claude)), where AI models battle with the same free skill. Like and sub for round two.

## License

MIT. Use it, fork it, make better edits than ours.

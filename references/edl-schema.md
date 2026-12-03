# EDL schema for render_edl.py

One JSON file. Times are seconds on the edit timeline (0 = first frame) unless noted.
Shots play end to end; a cut is where one shot ends. Build it with a small Python
script (see assets/example_make_edl.py) so beat times come from beats.json and SFX
names resolve from the library index, never typed by hand.

```json
{
  "out": "/abs/path/edit.mp4",
  "size": [1080, 1920],          // 9:16 TikTok; [1920,1080] for YouTube
  "fps": 60,
  "lufs": -14,
  "crf": 17,
  "sfx_root": "./sfx-library",
  "sfx_over_db": 6,              // default hit level over the song (loudest 150 ms vs song RMS)
  "sfx_ref": "local",            // "local": level each hit against the song in the same 150 ms (use this); default: song RMS
  "camera": "work/motion.json",  // per-frame camera curves from motion.py (references/motion.md); omit for none
  "camera_gain": 1.0,            // scales the whole camera (1.0..1.4)
  "motion_blur": true,           // shutter blur from camera + fx speed (default true when camera is set)
  "shutter": 0.5,                // open fraction of a frame (0.5 = 180 degrees)
  "mb_samples": 6,               // max blur samples (6 full size, 4 preview)
  "cover_cap": 1.18,             // max extra zoom used to keep the frame edge from showing under camera moves
  "music": {
    "file": "/abs/song.wav", "start": 29.52,   // song time at edit 0 (put the drop here)
    "gain_db": 0, "duck_db": 7, "fade_in": 0, "fade_out": 0.8,
    "dropouts": [[11.37, 11.89]]               // music silent (20 ms fades), e.g. 1 beat before the payoff
  },
  "voice": [ {"t": 3.66, "file": "voice/voice_20_...wav", "over_db": 7, "duck_db": 7} ],
  "shots": [
    {"clip": "/abs/clip.mp4", "in": 0.15, "dur": 0.464,
     "speed": 0.65,                      // constant speed, or
     "ramp": [[0, 1.4], [0.4, 1.0], [1, 0.7]],   // [fraction of shot, speed] keyframes
     "focus": 0.45, "focus_y": 0.5,      // crop centre for 16:9 -> 9:16 (0 left, 1 right)
     "scale": 1.0,                       // >1 crops tighter
     "fit": false,                       // BANNED for edits (owner 2026-12-02: window look not approved); full-bleed only
     "fit_w": 0.6,                       // fit: keep this share of the source width (0.55..0.7 keeps a medium a medium)
     "fit_fill": "blur",                 // fit: "blur" (default, the shot itself blurred and dimmed) or "black" (cinema band)
     "subject": [0.45, 0.62],            // subject eye point, source fractions (after letterbox crop), from the scan track
     "place": [0.618, 0.62],             // frame point it lands on (thirds 0.333/0.667, phi 0.382/0.618); in fit, x inside the window
     "subject_to": [0.5, 0.62], "place_to": [0.667, 0.62],   // optional: eased pan to a second framing over the shot
     "push_c": [0.5, 0.5],               // centre of push / zoom / shake warp (default: place, else the frame centre)
     "push": 0.06,                       // slow zoom across the shot
     "grade": "gojo",                    // none | punch | sukuna | gojo | purple | mono
     "hflip": false, "autocrop": true}   // autocrop removes letterbox bars (default on)
  ],
  "fx": [
    {"t": 0.0, "type": "zoom", "amount": 0.08, "dur": 0.3},
    {"t": 1.82, "type": "shake", "px": 36, "dur": 0.4},
    {"t": 1.82, "type": "flash", "frames": 2, "color": [255, 70, 50]},
    {"t": 12.82, "type": "invert", "frames": 3},
    {"t": 0.46, "type": "chroma", "px": 16, "dur": 0.25},
    {"t": 8.70, "type": "blur", "px": 60, "dur": 0.12},
    {"t": 4.57, "type": "glow", "t1": 6.41, "amount": 0.7},
    {"t": 9.15, "type": "mono", "t1": 9.6},
    {"t": 18.12, "type": "impact_frame", "frames": 2},          // fxlib effects: see references/effects.md
    {"t": 14.52, "type": "spin", "dur": 0.12},                  // transitions sit ON the cut
    {"t": 17.203, "type": "grade", "grade": "mono", "t1": 17.663},  // colour filters: both edges on the beat grid (rule 49)
    {"t": 9.103, "type": "grade", "grade": [1, 1, 1, 1.05, 0.12, 0.04], "t1": 10.457, "ease_in": 0.9}  // eased only on a swell
  ],
  "hits": [
    {"t": 12.82, "over_db": 11, "duck_db": 9, "duck_hold": 0.4,
     "layers": [
       {"file": "impact/impact_04_...wav"},
       {"file": "sub-drop/sub-drop_01_...wav", "db": -1},
       {"file": "explosion-rumble/explosion-rumble_07_...wav", "db": -4, "max_len": 2.0, "offset": 0.0}
     ]}
  ],
  "text": [
    {"t": 3.66, "t1": 5.28, "words": [["DOMAIN", 3.71], ["EXPANSION", 4.38]],
     "color": [110, 170, 255], "y": 0.40, "size": 175, "font": "anton", "stroke": 10, "glow": 18},
    {"t": 21.4, "t1": 99, "caps": false, "x": 0.6, "y": 0.28, "size": 76,   // x: card centre, in the negative space
     "words": [["the", 21.4], ["king", 21.65], ["of", 21.9], ["curses", 22.15]]},
    {"t": 16.49, "t1": 99, "dim": 0.3,
     "words": [["GOJO", 16.49, [110,170,255]], ["VS", 16.72, [255,255,255]], ["SUKUNA", 16.95, [255,70,50]]]}
  ],
  "global": {"vignette": 0.3, "glow": 0.0, "grade": "punch"}
}
```

Notes
- Text defaults to a line that fills in as each word arrives. For a clean one-word replacement, set
  `"mode": "single"`. Each word appears at its own absolute edit time and stays until the next start
  or the exclusive `t1` boundary. This mode defaults to the frame center and uses no pop or exit fade.
  Set the real words and times in `"words"`, then use `"font": "coolvetica-heavy", "size": 205,
  "stroke": 6, "glow": 0, "caps": false` for the 1080-wide Sukuna treatment. For centered text in a
  landscape video, check the rendered size and adjust for its shorter frame height.
- A constant watermark can use a separate single-mode card with one entry (the full handle),
  `"opacity": 0.26`, a smaller size and a position clear of platform UI. The card runs from its
  start through the chosen end. Screen placement and opacity are editable choices.
- Every SFX layer is trimmed to its first loud sample (10% of peak, minus 4 ms) so the
  transient lands on the frame. Layers are balanced by their loudest 150 ms (`db` is relative),
  then the whole hit is set `over_db` above the song's RMS.
- The music ducks `duck_db` under each hit: 12 ms attack, `duck_hold` (0.12 s) hold, 0.35 s release.
- Voice gets its own stem and ducks the music for its length.
- The master: gain to `lufs`, then a brickwall limiter (ceiling -2.5 dBFS, lowered until true peak <= -1.2).
  The manifest records the limiter's biggest squash; over 8 dB means the hits are too hot.
- Shot fx names: flash frames count from `t`; invert lasts `frames`; zoom/shake/chroma/blur decay over `dur`.
  The full list (30+ built-in and fxlib effects, params, when to use) is `references/effects.md`; an unknown type
  stops the render. Aliases: `flash_white`, `flash_red`, `flash_black`.
- A layer's `max_len` cuts long tails (impacts 0.4 to 0.8, sub-drops 0.7 to 1.2): a long tail from one hit makes
  the next hit measure too loud and pushes the limiter.
- A per-hit `duck_db` overrides the music `duck_db` (the global value must be non-zero for ducking to run).
- Fonts: anton (default), impact, poppins (Black), montserrat (Black), or a .ttf path.
- Output: OUT.mp4, OUT.manifest.json, stems in OUT_work/ (or --work): music.wav, sfx.wav, voice.wav, mix_raw.wav, mix.wav, video.mp4.

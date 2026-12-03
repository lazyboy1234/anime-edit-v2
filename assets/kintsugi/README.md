# Kintsugi example (Body Rock, Gojo vs Toji)

A complete edit as code: `edit.json` holds the shots, time maps, camera keys, grades, caption words and times, the motif's states and the hit list; `render.py` renders it natively at 1920x1080 and encodes 1080p and 720p; `mix.py` synthesises every sound effect and mixes it under the locked song.

- `uv run render.py rough` plain picture on the song (check joins first)
- `uv run render.py final` full look; `--alt shatter` renders the payoff alternative; `--nocaps` a wordless version; `--frames A:B` a quick range preview
- `uv run mix.py` writes `mix.wav` (used by the final render when present), `sfx.wav`, `sfx-levels.json`

Source and song paths in `edit.json` are relative to the contest folder this edit was made in; point `sources` and `song` at your own files. Set `ANIME_EDIT_FONT` to a caption font if Coolvetica Hv Comp is not in `~/Library/Fonts`.

The technique is explained in [the motif reference](../../references/seam-motif.md).

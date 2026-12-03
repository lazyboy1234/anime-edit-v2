# A screen-space motif that carries the story (the Kintsugi method)

One drawn element on the frame itself changes state at each story beat, so a muted viewer can tell who has control from that element alone. Worked example: `assets/kintsugi/` (a crack drawn across the frame by Toji's blade, mended in gold by Gojo, charged violet by Purple, torn open on the hit).

## Build
- **Birth on an on-screen action and a lyric hit.** The crack is drawn along a blade that sweeps across the frame on the sung word TAKE, so the motif has a cause in the footage.
- **States as data.** `edit.json` → `seam.keys`: `[{t, state, until}]` (draw, red, dim, heat, gold, violet, split, none, ghost). Each state sets colour, width, glow, opacity and the offset between the two halves of the frame. Put each key on a measured musical attack.
- **Geometry.** A seeded jagged polyline (midpoint jitter + slow sine wander + short branches). A filled polygon of everything on one side is the mask that shifts that half along the line's normal: a visible offset says "broken", closing it says "mended".
- **Readability.** Always draw a dark outline (line width + ~9 px at 1080p, 75% opacity) under the coloured line. Without it gold vanishes on a gold grade and violet on Purple footage. Check at phone size.
- **Payoff on blown-out footage.** Anime impact frames often go white. A light-coloured effect disappears there, so open a *dark* void (near-black tinted to the phase) with hot rims, dim the surrounding picture by about a third, and flood with light only in the last 20% before the cut.
- **Negative accents.** For a 1 to 2 frame negative flash, invert luminance and tint it to the phase colour. A plain RGB invert turns purple into green and breaks the colour story.
- **End with the consequence.** Remove the motif when the consequence shot appears, then let a faint ghost of it return once on the last sung word.

## Check
- Same-shot before/after frames at each state change, at 30 fps around the payoff, and a 2 fps sheet of the whole cut.
- Render one real alternative for the payoff (here: tear along the line vs shatter into shards) and keep the one that pays off the setup and stays readable; record why.

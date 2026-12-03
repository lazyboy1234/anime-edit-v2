# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "soundfile"]
# ///
"""Kintsugi sound design. Every effect is synthesised here (no samples), placed under the locked song.
uv run mix.py   ->  mix.wav, sfx.wav, sfx-levels.json
The song is used from sample zero, untouched in time. Only local gain (a short duck under the biggest hit),
a song lift, an end fade and a peak limiter are applied."""
import json, os
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt
from scipy.ndimage import minimum_filter1d, uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
E = json.load(open(os.path.join(HERE, "edit.json")))
song, SR = sf.read(os.path.normpath(os.path.join(HERE, E["song"])), dtype="float64", always_2d=True)
assert SR == 48000 and song.shape[0] == 1804800, (SR, song.shape)
N = song.shape[0]
rng = np.random.default_rng(3)

def db(x): return 10 ** (x / 20)
def tt(d): return np.arange(int(d * SR)) / SR
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)
def lp(x, f): return sosfilt(butter(2, f, "low", fs=SR, output="sos"), x)
def hp(x, f): return sosfilt(butter(2, f, "high", fs=SR, output="sos"), x)
def norm(x): return x / (np.abs(x).max() + 1e-12)

# ---- generators (each returns a mono signal and the offset of its "hit" point inside it)
def whoosh(dur=0.45, lo=300, hi=3500):
    n = rng.normal(0, 1, int(dur * SR)); t = tt(dur); u = t / dur
    out = np.zeros_like(n); step = 1024
    for i in range(0, len(n), step):       # sweeping band, rising towards the hit
        f = lo * (hi / lo) ** u[i]; out[i:i + step] = bp(n[max(0, i - 2048):i + step], f * 0.6, min(f * 1.6, 20000))[-len(n[i:i + step]):]
    env = u ** 2.2 * np.exp(-np.maximum(0, u - 0.92) * 40)
    return norm(out * env), dur

def sub(f0=80, f1=35, dur=1.2, decay=0.35):
    t = tt(dur); f = f1 + (f0 - f1) * np.exp(-t / 0.12); ph = 2 * np.pi * np.cumsum(f) / SR
    return norm(np.sin(ph) * np.exp(-t / decay) * np.minimum(1, t / 0.004)), 0.0

def crack(dur=0.25, bright=3000):
    t = tt(dur); n = rng.normal(0, 1, len(t))
    x = hp(n, bright) * np.exp(-t / 0.018) + 0.6 * bp(n, 900, 2500) * np.exp(-t / 0.05)
    for k in range(5):                        # splintering clicks
        i = int(rng.uniform(0.003, 0.06) * SR); x[i:i + 60] += rng.normal(0, 3, 60) * np.exp(-np.arange(60) / 12)
    return norm(x), 0.0

def scrape(dur=0.5):
    t = tt(dur); n = rng.normal(0, 1, len(t))
    x = bp(n, 3200, 6500) * (0.6 + 0.4 * np.sin(2 * np.pi * 37 * t)) * np.exp(-t / 0.18)
    return norm(x), 0.0

def shimmer(dur=1.6, base=1180):
    t = tt(dur); x = np.zeros_like(t)
    for k, r in enumerate([1, 1.51, 2.02, 2.73, 3.41, 4.17]):   # inharmonic, bell-like
        x += np.sin(2 * np.pi * base * r * t + k) * np.exp(-t / (0.9 / (1 + k * 0.3))) / (1 + k * 0.5)
    x *= np.minimum(1, t / 0.01) * (1 + 0.25 * np.sin(2 * np.pi * 9 * t))
    return norm(x), 0.0

def boom(dur=1.6):
    s, _ = sub(70, 32, dur, 0.5); t = tt(dur); n = rng.normal(0, 1, len(t))
    body = lp(n, 400) * np.exp(-t / 0.12)
    return norm(s + 0.45 * norm(body)), 0.0

def hum(dur=2.53, f=55.0):
    t = tt(dur)
    x = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 2.003 * t) + 0.25 * np.sin(2 * np.pi * f * 3.01 * t) + 0.15 * np.sin(2 * np.pi * 440.7 * t)
    x *= (1 + 0.3 * np.sin(2 * np.pi * 4.2 * t)) * np.minimum(1, t / 0.3) * np.minimum(1, (dur - t) / 0.15)
    return norm(x), 0.0

def zap(dur=0.35):
    t = tt(dur); f = 3200 * np.exp(-t / 0.06) + 160; ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.tanh(3 * np.sin(ph)) * np.exp(-t / 0.12)
    return norm(x), 0.0

def rumble(dur=2.0):
    t = tt(dur); n = rng.normal(0, 1, len(t))
    return norm(lp(n, 140) * np.exp(-t / 0.7) * np.minimum(1, t / 0.02)), 0.0

def ring(dur=2.0):
    t = tt(dur)
    return norm((np.sin(2 * np.pi * 1760 * t) + 0.5 * np.sin(2 * np.pi * 2645 * t)) * np.exp(-t / 0.8) * np.minimum(1, t / 0.05)), 0.0

def air(dur=1.0):
    t = tt(dur); n = rng.normal(0, 1, len(t)); u = t / dur
    return norm(hp(n, 5000) * np.sin(np.pi * u) ** 2), dur * 0.5

def slash(dur=0.3):
    t = tt(dur); n = rng.normal(0, 1, len(t))
    x = bp(n, 1800, 7000) * np.exp(-((t - 0.05) / 0.04) ** 2) + 0.4 * hp(n, 6000) * np.exp(-t / 0.1)
    return norm(x), 0.05

GEN = dict(whoosh=whoosh, sub=sub, crack=crack, scrape=scrape, shimmer=shimmer, boom=boom, hum=hum, zap=zap, rumble=rumble, ring=ring, air=air, slash=slash)

# ---- the cue sheet: time (edit seconds) of the hit point, generator, peak level in dBFS, stereo pan (-1..1), args
CUES = [
    (2.505, "whoosh", -24, -0.3, dict(dur=0.5, lo=200, hi=1800)),     # into Toji's grin
    (7.800, "whoosh", -22, 0.2, dict(dur=0.4, lo=400, hi=5000)),      # blade rushes in
    (7.800, "crack", -14, 0.0, {}),                                   # TAKE: the frame cracks
    (7.800, "scrape", -20, 0.3, {}),                                  # metal along the seam
    (7.800, "sub", -15, 0.0, dict(f0=90, f1=40, dur=0.8, decay=0.2)),
    (9.067, "slash", -16, -0.2, {}),                                  # BOW
    (9.067, "sub", -19, 0.0, dict(f0=70, f1=40, dur=0.6, decay=0.15)),
    (16.167, "whoosh", -26, 0.0, dict(dur=0.6, lo=150, hi=900)),      # the hand starts to heal
    (17.700, "shimmer", -17, 0.0, {}),                                # PARTY: gold
    (17.700, "sub", -17, 0.0, dict(f0=60, f1=38, dur=0.9, decay=0.3)),
    (22.767, "whoosh", -22, 0.0, dict(dur=0.5, lo=250, hi=4000)),     # the eye opens (drop)
    (22.767, "sub", -14, 0.0, dict(f0=75, f1=34, dur=1.2, decay=0.4)),
    (22.767, "air", -26, 0.0, dict(dur=1.2)),
    (24.800, "crack", -22, 0.4, dict(bright=1800)),                   # chains
    (26.833, "hum", -24, 0.0, dict(dur=2.53)),                        # Purple charges: steady hum, no riser
    (29.367, "zap", -18, 0.0, {}),                                    # Purple fired
    (29.367, "whoosh", -22, 0.0, dict(dur=0.3, lo=500, hi=6000)),
    (32.390, "boom", -5, 0.0, {}),                                    # BIGGEST: the frame tears open
    (32.390, "crack", -9, 0.0, dict(bright=1200)),
    (32.390, "scrape", -15, 0.0, {}),
    (32.933, "rumble", -16, 0.0, {}),                                 # the wound
    (32.933, "ring", -30, 0.0, {}),
    (35.033, "air", -27, 0.0, dict(dur=1.4)),                         # sunset
    (36.467, "shimmer", -27, 0.0, dict(dur=1.1, base=1480)),          # NEED: the ghost seam
]

def place(bus, sig, hit_off, t, level, pan):
    sig = sig * db(level)
    i0 = int(round((t - hit_off) * SR)); i1 = i0 + len(sig)
    a, b = max(0, i0), min(N, i1)
    if a >= b: return
    s = sig[a - i0:b - i0]
    gl, gr = np.sqrt((1 - pan) / 2) * np.sqrt(2), np.sqrt((1 + pan) / 2) * np.sqrt(2)
    bus[a:b, 0] += s * min(gl, 1); bus[a:b, 1] += s * min(gr, 1)

sfx = np.zeros((N, 2))
levels = []
for t, g, lvl, pan, kw in CUES:
    sig, off = GEN[g](**kw); place(sfx, sig, off, t, lvl, pan)
    levels.append(dict(t=t, sfx=g, peak_dbfs=lvl))

# ---- song: lift, local duck under the biggest hit, end fade
SONG_GAIN_DB = 5.5
g = np.full(N, db(SONG_GAIN_DB))
def ramp_gain(t0, t1, t2, t3, depth_db):
    tv = np.arange(N) / SR; d = np.ones(N)
    up = (tv >= t0) & (tv < t1); d[up] = 1 + (db(depth_db) - 1) * (tv[up] - t0) / (t1 - t0)
    d[(tv >= t1) & (tv < t2)] = db(depth_db)
    dn = (tv >= t2) & (tv < t3); d[dn] = db(depth_db) + (1 - db(depth_db)) * (tv[dn] - t2) / (t3 - t2)
    return d
g *= ramp_gain(32.36, 32.39, 32.70, 33.30, -4.0)
fade = np.ones(N); tv = np.arange(N) / SR; m = tv > 37.0; fade[m] = np.cos((tv[m] - 37.0) / 0.6 * np.pi / 2) ** 2
mix = song * (g * fade)[:, None] + sfx * fade[:, None]

# ---- peak limiter to -1.8 dBFS (5 ms lookahead, smooth release); intersample margin checked afterwards with ffmpeg
thr = db(-1.8)
pk = np.abs(mix).max(1)
gain = np.minimum(1.0, thr / np.maximum(pk, 1e-9))
gain = minimum_filter1d(gain, 240)
gain = uniform_filter1d(gain, 240)
gain = np.minimum(gain, minimum_filter1d(gain, 240))
mix = mix * gain[:, None]
mix = np.clip(mix, -thr, thr)

sf.write(os.path.join(HERE, "mix.wav"), mix.astype(np.float32), SR, subtype="PCM_24")
sf.write(os.path.join(HERE, "sfx.wav"), sfx.astype(np.float32), SR, subtype="PCM_24")
# per-hit loudness of the SFX bus alone in a 150 ms window after each hit time
out = []
for t in sorted(set(c[0] for c in CUES)):
    a = int(t * SR); w = sfx[a:a + int(0.15 * SR)]
    out.append(dict(t=t, sfx_rms_dbfs=round(20 * np.log10(np.sqrt((w ** 2).mean()) + 1e-12), 1), sfx_peak_dbfs=round(20 * np.log10(np.abs(w).max() + 1e-12), 1)))
json.dump(dict(cues=levels, per_hit=out, song_gain_db=SONG_GAIN_DB, limiter_min_gain_db=round(20 * np.log10(gain.min()), 2)), open(os.path.join(HERE, "sfx-levels.json"), "w"), indent=1)
loud = max(out, key=lambda r: r["sfx_rms_dbfs"])
print("samples", mix.shape, "loudest sfx hit", loud, "limiter min gain dB", round(20 * np.log10(gain.min()), 2))

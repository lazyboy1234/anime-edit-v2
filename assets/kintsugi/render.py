# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "opencv-python-headless", "pillow"]
# ///
"""Kintsugi renderer. Reads edit.json, renders 1920x1080 natively, encodes 1080 and 720.

uv run render.py rough            plain picture on the song (cuts and time maps only)
uv run render.py final            full look: grades, seam, hits, captions, mix
uv run render.py final --alt shatter   payoff alternative B
uv run render.py final --nocaps   same cut without words (muted readability check)
Options: --frames A:B renders only that output range to a preview (no mux of full length).
"""
import argparse, json, math, os, subprocess, sys, shutil
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.environ.get("ANIME_EDIT_FONT", os.path.expanduser("~/Library/Fonts/Coolvetica Hv Comp.otf"))
E = json.load(open(os.path.join(HERE, "edit.json")))
W, H = E["size"]; FPS = E["fps"]; N = E["frames"]
SRC = {k: os.path.normpath(os.path.join(HERE, v)) for k, v in E["sources"].items()}
OPT = {"alt": "split", "nocaps": False, "mode": "final"}

# ------------------------------------------------------------------ helpers
def smooth(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

def interp_keys(t, keys, ease=True):
    """keys: [[t, v...]]. Returns list of values; smoothstep between keys if ease."""
    if t <= keys[0][0]: return list(keys[0][1:])
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            u = (t - a[0]) / max(b[0] - a[0], 1e-9); u = smooth(u) if ease else u
            return [x + (y - x) * u for x, y in zip(a[1:], b[1:])]
    return list(keys[-1][1:])

def env(t, t0, attack=0.0, decay=0.15):
    """0..1 pulse at t0: linear attack then exponential decay."""
    d = t - t0
    if d < -attack or d > decay * 6: return 0.0
    if d < 0: return 1 + d / max(attack, 1e-9)
    return math.exp(-d / decay)

def shot_at(f):
    for s in E["shots"]:
        if s["f0"] <= f < s["f1"]: return s
    return E["shots"][-1]

# ------------------------------------------------------------------ looks
def lum(x): return x[..., 0] * 0.299 + x[..., 1] * 0.587 + x[..., 2] * 0.114

def sat(x, s):
    l = lum(x)[..., None]; return l + (x - l) * s

def contrast(x, c, pivot=0.45): return (x - pivot) * c + pivot

def bloom(x, thr=0.72, strength=0.6, rad=31, tint=(1, 1, 1)):
    small = cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    l = lum(small)
    m = np.clip((l - thr) / (1 - thr), 0, 1)[..., None] * small
    m = cv2.GaussianBlur(m, (0, 0), rad / 4)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_LINEAR)
    return x + m * strength * np.array(tint, np.float32)

_VIG = None
def vignette(x, amt):
    global _VIG
    if _VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        _VIG = np.clip(1 - (r - 0.55) * 0.9, 0, 1)[..., None]
    return x * (1 - amt + amt * _VIG)

def look(x, name, k, t):
    """Each story phase has its own look; k = strength 0..1 (keyed per shot)."""
    if k <= 0 or OPT["mode"] == "rough": return x
    if name == "infinity":   # cold, crisp, clean blue: Gojo untouchable
        y = contrast(x, 1.12); y = sat(y, 1.18)
        y = y * np.array([0.93, 1.0, 1.10], np.float32) + np.array([0.0, 0.01, 0.03], np.float32)
    elif name == "control":  # Toji: colour drained, only the red survives
        r = np.clip((x[..., 0] - np.maximum(x[..., 1], x[..., 2])) * 3.5, 0, 1)[..., None]
        g = lum(x)[..., None] * np.array([0.92, 1.0, 1.0], np.float32)
        y = g * (1 - r) + sat(x, 1.5) * np.array([1.12, 0.8, 0.8], np.float32) * r
        y = contrast(y, 1.25, 0.4) * 0.92
        y = vignette(y, 0.55)
    elif name == "heal":     # the red hand, dark and hot
        y = contrast(x, 1.2, 0.35) * np.array([1.12, 0.82, 0.78], np.float32)
        y = vignette(y, 0.7)
    elif name == "gold":     # the return: warm gold, light everywhere
        y = contrast(sat(x, 1.1), 1.08, 0.5) * np.array([1.06, 0.99, 0.84], np.float32)
        y = bloom(y, 0.8, 0.3, 41, (1.0, 0.85, 0.5))
    elif name == "violet":   # Purple
        y = sat(x, 1.15) * np.array([1.06, 0.88, 1.15], np.float32)
        y = bloom(y, 0.7, 0.5, 35, (0.85, 0.55, 1.0))
    elif name == "after":    # sunset aftermath: soft, warm, quiet
        y = sat(x, 0.92) * np.array([1.06, 0.95, 0.84], np.float32)
        y = y * 0.94 + 0.035
        y = vignette(y, 0.5)
    else:
        y = x
    return x + (y - x) * k

# ------------------------------------------------------------------ seam (the motif)
def make_seam():
    S = E["seam"]; rng = np.random.default_rng(S["seed"])
    p0 = np.array([S["p0"][0] * W, S["p0"][1] * H]); p1 = np.array([S["p1"][0] * W, S["p1"][1] * H])
    d = p1 - p0; L = np.linalg.norm(d); u = d / L; n = np.array([-u[1], u[0]])  # n points to the right-ish
    if n[0] < 0: n = -n
    k = 22; ts = np.linspace(0, 1, k)
    off = rng.normal(0, 1, k) * W * 0.018
    off[0] = off[-1] = 0
    off = off + np.sin(ts * math.pi * 2.3) * W * 0.02
    pts = [p0 + d * t + n * o for t, o in zip(ts, off)]
    pts = np.array(pts, np.float32)
    # densify with tiny jitter for a broken edge
    dense = []
    for a, b in zip(pts, pts[1:]):
        for j in range(6):
            q = a + (b - a) * (j / 6); dense.append(q + rng.normal(0, 1.6, 2))
    dense.append(pts[-1]); dense = np.array(dense, np.float32)
    branches = []
    for idx in (5, 11, 16):
        a = pts[idx]; ang = math.atan2(u[1], u[0]) + rng.choice([-1, 1]) * rng.uniform(0.6, 1.1)
        seg = [a]; cur = a.copy()
        for _ in range(4):
            cur = cur + np.array([math.cos(ang), math.sin(ang)]) * W * 0.018 + rng.normal(0, 4, 2); seg.append(cur.copy())
        branches.append(np.array(seg, np.float32))
    # side mask: everything right of the seam
    poly = np.concatenate([dense, [[W + 50, H + 50], [W + 50, -50]]]).astype(np.int32)
    side = np.zeros((H, W), np.uint8); cv2.fillPoly(side, [poly], 1)
    cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))])
    return dict(pts=dense, br=branches, side=side.astype(bool), n=n, cum=cum, L=cum[-1])

SEAM = None
def seam_state(t):
    st = None
    for k in E["seam"]["keys"]:
        if t >= k["t"]: st = k
    return st

def draw_mask(pts_list, width, scale=1):
    m = np.zeros((H // scale, W // scale), np.uint8)
    for p in pts_list:
        if len(p) > 1: cv2.polylines(m, [np.round(p / scale * 16).astype(np.int32)], False, 255, max(1, int(width / scale)), cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255

def partial(pts, cum, a, b):
    """sub polyline with cumulative length between a and b."""
    sel = pts[(cum >= a) & (cum <= b)]
    return sel

def shift(img, dx, dy, border=cv2.BORDER_REFLECT):
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=border)

def apply_seam(x, t):
    st = seam_state(t)
    if st is None or st["state"] == "none" or OPT["mode"] == "rough": return x
    s = SEAM; n = s["n"]; name = st["state"]; dt = t - st["t"]
    pts = s["pts"]; brs = s["br"]
    gap = 0.0; core_col = np.array([1, 0.25, 0.2], np.float32); glow_col = core_col; op = 1.0; width = 5; glow = 0.8; drawn = s["L"]; show_br = True
    if name == "draw":
        u = smooth(dt / (st["until"] - st["t"])); drawn = s["L"] * u
        core_col = np.array([1.0, 0.95, 0.9], np.float32); glow_col = np.array([1.0, 0.3, 0.2], np.float32)
        gap = 26 * u; width = 7; glow = 1.6; show_br = u > 0.9
    elif name == "red":
        core_col = np.array([0.95, 0.12, 0.10], np.float32); glow_col = core_col
        gap = 26 - 12 * smooth(dt / 0.6); width = 5; glow = 0.7 + 0.25 * sum(env(t, h["t"], 0, 0.12) for h in E["hits"])
        if t < 8.4: core_col = core_col + (np.array([1, 0.9, 0.85], np.float32) - core_col) * (1 - smooth((t - 8.1) / 0.3))
    elif name == "dim":
        core_col = np.array([0.6, 0.08, 0.08], np.float32); glow_col = core_col; gap = 14; width = 4; op = 0.55; glow = 0.35
    elif name == "heat":
        u = smooth(dt / 1.5)
        core_col = np.array([1.0, 0.3 + 0.45 * u, 0.1 + 0.1 * u], np.float32); glow_col = np.array([1, 0.4, 0.1], np.float32)
        gap = 14; width = 5 + 2 * u; op = 0.7 + 0.3 * u; glow = 0.6 + 1.0 * u
    elif name == "gold":
        u = smooth(dt / 0.25)
        gap = 14 * (1 - u)  # the frame closes: mended
        core_col = np.array([1.0, 0.80, 0.33], np.float32); glow_col = np.array([1.0, 0.72, 0.25], np.float32)
        width = 9 - 3 * smooth(dt / 1.5); glow = 2.4 * math.exp(-dt / 0.5) + 0.55
        op = 1.0 if dt < 3 else max(0.6, 1 - (dt - 3) * 0.08)
    elif name == "violet":
        u = smooth(dt / 0.5)
        core_col = np.array([0.95, 0.75, 1.0], np.float32); glow_col = np.array([0.65, 0.25, 1.0], np.float32)
        width = 6 + 3 * smooth((t - 26.833) / 5.5); glow = 0.8 + 1.4 * smooth((t - 26.833) / 5.5) + 0.6 * env(t, 29.367, 0, 0.2)
        op = 0.65 + 0.35 * u
    elif name == "split":
        u = (t - st["t"]) / (st["until"] - st["t"])
        if OPT["alt"] == "shatter":
            return apply_shatter(x, t, u)
        core_col = np.array([1, 0.95, 1], np.float32); glow_col = np.array([0.75, 0.35, 1.0], np.float32)
        gap = 10 + 260 * (1 - (1 - u) ** 2.2); width = 10; glow = 2.5
    elif name == "ghost":
        u = (t - st["t"]) / (st["until"] - st["t"])
        core_col = np.array([1.0, 0.82, 0.45], np.float32); glow_col = core_col
        drawn = s["L"]; op = 0.9 * math.sin(math.pi * min(u * 1.4, 1.0)); width = 4; glow = 1.2; show_br = False
        if op <= 0.01: return x
    # split the frame along the seam
    if gap > 0.3:
        side = s["side"][..., None]
        if name == "split":
            # the frame tears open: a dark void between the halves, hot violet-white rims, light pouring in at the end
            void = np.empty_like(x); void[:] = np.array([0.03, 0.0, 0.07], np.float32)
            sidef = side.astype(np.float32)[..., 0]
            lx = shift(x, -n[0] * gap / 2, -n[1] * gap / 2); rx = shift(x, n[0] * gap / 2, n[1] * gap / 2)
            lm = shift(1 - sidef, -n[0] * gap / 2, -n[1] * gap / 2, cv2.BORDER_REPLICATE)[..., None]
            rm = shift(sidef, n[0] * gap / 2, n[1] * gap / 2, cv2.BORDER_REPLICATE)[..., None]
            cover = np.clip(lm + rm, 0, 1)
            x = void * (1 - cover) + lx * lm + rx * rm
            # the halves dim so the tear reads even on blown-out footage
            x = x * (1 - 0.35 * smooth(u / 0.3) * cover)
            rims = [pts - n * gap / 2, pts + n * gap / 2]
            m = draw_mask(rims, 9)
            glowm = cv2.resize(cv2.GaussianBlur(cv2.resize(m, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 9), (W, H))
            x = x + glowm[..., None] * glow_col * 2.2
            x = x * (1 - m[..., None]) + core_col * m[..., None]
            # energy flickers inside the void
            core = draw_mask([pts], max(2.0, gap * 0.12))
            x = x + core[..., None] * np.array([0.6, 0.3, 1.0], np.float32) * (0.5 + 0.5 * math.sin(t * 90))
            fl = smooth((u - 0.8) / 0.2)  # light floods in on the last frames
            return x + (np.array([0.95, 0.88, 1.0], np.float32) - x) * fl
        else:
            rx = shift(x, n[0] * gap, n[1] * gap)
            dark = np.array([0.05, 0.0, 0.0], np.float32)
            x = np.where(side, rx, x)
            # thin dark gap edge where the halves separated
            gm = draw_mask([pts + n * gap / 2], max(2, gap * 0.9))
            x = x * (1 - gm[..., None]) + dark * gm[..., None]
    lines = [partial(pts, s["cum"], 0, drawn)]
    if show_br: lines += brs
    m = draw_mask(lines, width * 1.7)
    edge = draw_mask(lines, width * 1.7 + 9)
    x = x * (1 - edge[..., None] * 0.75 * op) + np.array([0.04, 0.02, 0.03], np.float32) * edge[..., None] * 0.75 * op
    gsmall = cv2.GaussianBlur(cv2.resize(m, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 7) * 1.8
    g = cv2.resize(gsmall, (W, H))[..., None]
    x = x + g * glow_col * glow * op
    x = x * (1 - m[..., None] * op) + core_col * m[..., None] * op
    if name == "gold":
        x = gold_extras(x, t, dt, pts, s["cum"], s["L"])
    if name == "violet":
        x = violet_flow(x, t, pts, s["cum"], s["L"])
    if name == "draw":   # hot tip of the blade cut
        tip = partial(pts, s["cum"], 0, drawn)
        if len(tip): x = blob(x, tip[-1], 38, np.array([1, 0.9, 0.85], np.float32), 1.6)
    return x

def blob(x, p, r, col, a):
    x0, y0 = int(p[0]), int(p[1]); R = int(r * 3)
    xa, xb, ya, yb = max(0, x0 - R), min(W, x0 + R), max(0, y0 - R), min(H, y0 + R)
    if xa >= xb or ya >= yb: return x
    yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
    g = np.exp(-((xx - p[0]) ** 2 + (yy - p[1]) ** 2) / (2 * r * r))[..., None]
    x[ya:yb, xa:xb] += g * col * a
    return x

def point_at(pts, cum, s):
    i = int(np.searchsorted(cum, s)); i = min(max(i, 1), len(pts) - 1)
    a, b = pts[i - 1], pts[i]; u = (s - cum[i - 1]) / max(cum[i] - cum[i - 1], 1e-6)
    return a + (b - a) * u

def gold_extras(x, t, dt, pts, cum, L):
    rng = np.random.default_rng(11)
    # sparks burst off the seam on PARTY
    if dt < 1.2:
        for i in range(70):
            s0 = rng.uniform(0, L); p = point_at(pts, cum, s0)
            v = rng.normal(0, 1, 2) * rng.uniform(150, 650); life = rng.uniform(0.5, 1.2)
            if dt < life:
                q = p + v * dt + np.array([0, 300]) * dt * dt
                x = blob(x, q, rng.uniform(2.5, 6), np.array([1, 0.8, 0.4], np.float32), 1.4 * (1 - dt / life))
    # a glint runs down the seam on every beat
    beat0, per = 17.695, 0.5094
    ph = ((t - beat0) % (per * 2)) / (per * 2)
    p = point_at(pts, cum, ph * L)
    x = blob(x, p, 26, np.array([1, 0.9, 0.6], np.float32), 0.9)
    return x

def violet_flow(x, t, pts, cum, L):
    # energy pulses travelling down the seam towards the bottom of frame
    for k in range(5):
        s0 = ((t - 26.833) * 900 + k * L / 5) % L
        x = blob(x, point_at(pts, cum, s0), 22, np.array([0.9, 0.6, 1.0], np.float32), 0.9)
    return x

def apply_shatter(x, t, u):
    """Alternative B: the seam's branches spread across the whole frame and the picture breaks into shards."""
    s = SEAM; rng = np.random.default_rng(5)
    # voronoi-ish shards from random seeds near the seam
    if "shards" not in s:
        seeds = np.array([[rng.uniform(0, W), rng.uniform(0, H)] for _ in range(26)], np.float32)
        yy, xx = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
        dd = np.stack([(xx - a) ** 2 + (yy - b) ** 2 for a, b in seeds]); lab = dd.argmin(0).astype(np.uint8)
        lab = cv2.resize(lab, (W, H), interpolation=cv2.INTER_NEAREST)
        edges = (cv2.Laplacian(lab.astype(np.float32), cv2.CV_32F) != 0).astype(np.float32)
        edges = cv2.dilate(edges, np.ones((3, 3), np.uint8))
        s["shards"] = (seeds, lab, edges)
    seeds, lab, edges = s["shards"]
    crack = smooth(u / 0.3)
    out = x * (1 - 0.35 * crack)
    if u > 0.3:
        v = (u - 0.3) / 0.7
        out = np.empty_like(x); out[:] = np.array([0.03, 0.0, 0.07], np.float32)
        for i, (a, b) in enumerate(seeds):
            d = np.array([a - W / 2, b - H / 2]); d = d / (np.linalg.norm(d) + 1e-6)
            off = d * (v ** 1.6) * 420 + np.array([0, 1]) * v * v * 300
            m = (lab == i).astype(np.float32)
            xs = shift(x, off[0], off[1]); ms = shift(m, off[0], off[1], cv2.BORDER_CONSTANT)[..., None]
            out = out * (1 - ms) + xs * 0.65 * ms
    e = edges[..., None] * crack
    out = out * (1 - e) + np.array([1, 0.92, 1], np.float32) * e
    return out + (np.array([0.95, 0.88, 1.0], np.float32) - out) * smooth((u - 0.8) / 0.2)

# ------------------------------------------------------------------ hits
def apply_hits(x, t):
    if OPT["mode"] == "rough": return x
    for h in E["hits"]:
        k = h["kind"]; a = h.get("amt", 1)
        if k == "crack":
            e = env(t, h["t"], 0, 0.06); x = x + (1 - x) * 0.55 * e * a
        elif k == "redflash":
            e = env(t, h["t"], 0, 0.08); x = x + (np.array([1, 0.1, 0.08], np.float32) - x) * 0.5 * e * a
        elif k == "goldflash":
            e = env(t, h["t"], 0, 0.12); x = x + (np.array([1, 0.85, 0.5], np.float32) - x) * 0.75 * e * a
            # a light leak sweeps across on the downbeat after PARTY
            d = t - h["t"]
            if 0 <= d < 0.9:
                cx = -0.3 * W + (d / 0.9) * 1.6 * W
                xx = np.arange(W, dtype=np.float32)
                g = np.exp(-((xx - cx) / (W * 0.18)) ** 2)[None, :, None]
                x = x + g * np.array([1, 0.7, 0.3], np.float32) * 0.45 * math.sin(math.pi * d / 0.9)
        elif k == "violetflash":
            e = env(t, h["t"], 0, 0.1); x = x + (np.array([0.9, 0.7, 1], np.float32) - x) * 0.6 * e * a
        elif k == "drop":
            e = env(t, h["t"], 0, 0.1); x = x + (1 - x) * 0.6 * e
        elif k == "whiteout":
            d = t - h["t"]
            if 0 <= d < 0.2: x = x + (1 - x) * (1 - smooth(d / 0.2)) * 0.9
        elif k == "impact":
            d = t - h["t"]
            if 0 <= d < 2 / FPS - 1e-6: x = (1 - lum(np.clip(x, 0, 1)))[..., None] * np.array([0.9, 0.72, 1.0], np.float32)   # two violet negative frames on the biggest hit
    # chromatic split on the hardest hits
    ca = 0.0
    for h in E["hits"]:
        if h["kind"] in ("crack", "drop", "impact", "goldflash", "violetflash"):
            ca += 14 * env(t, h["t"], 0, 0.1) * h.get("amt", 1)
    if ca > 0.5:
        r = shift(x[..., 0], ca, 0); b = shift(x[..., 2], -ca, 0)
        x = np.stack([r, x[..., 1], b], -1)
    return x

def bump(t):
    """camera scale pulse and shake offsets from the hit list."""
    if OPT["mode"] == "rough": return 1.0, 0.0, 0.0
    sc = 1.0; sx = sy = 0.0
    for h in E["hits"]:
        e = env(t, h["t"], 0, 0.12)
        if e <= 0: continue
        amp = {"bump": 0.035, "crack": 0.06, "redflash": 0.04, "goldflash": 0.07, "drop": 0.09, "violetflash": 0.05, "impact": 0.08, "whiteout": 0.0}.get(h["kind"], 0)
        sc += amp * e * h.get("amt", 1)
        if h["kind"] in ("crack", "drop", "impact", "redflash"):
            ph = t * 63.0
            sx += math.sin(ph) * 22 * e; sy += math.cos(ph * 1.3) * 16 * e
    return sc, sx, sy

# ------------------------------------------------------------------ camera
def camera(img, s, t):
    z, cx, cy, rot = interp_keys(t, s["cam"])
    if OPT["mode"] == "rough": z, rot = max(z, 1.0), 0.0
    bs, sx, sy = bump(t); z *= bs
    # keep the frame covered: no black corners after rotation and shake
    th = math.radians(abs(rot))
    need = (math.cos(th) + math.sin(th) * H / W) if rot else 1.0
    need = max(need, math.cos(th) + math.sin(th) * W / H * (H / W)) if rot else 1.0
    zmin = need + (2 * max(abs(sx) / W, abs(sy) / H))
    z = max(z, zmin, 1.0)
    # clamp centre so the scaled image still covers the frame
    hw, hh = 0.5 / z, 0.5 / z
    cx = min(max(cx, hw), 1 - hw); cy = min(max(cy, hh), 1 - hh)
    M = cv2.getRotationMatrix2D((cx * W, cy * H), rot, z)
    M[0, 2] += W / 2 - cx * W + sx; M[1, 2] += H / 2 - cy * H + sy
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

# ------------------------------------------------------------------ captions
_CAP = {}
PHASE_GLOW = [(0, (60, 170, 255)), (7.8, (230, 30, 30)), (16.167, (255, 90, 30)), (17.6, (255, 190, 60)), (26.8, (175, 80, 255)), (32.933, (255, 150, 70))]
def glow_col(t):
    c = PHASE_GLOW[0][1]
    for a, col in PHASE_GLOW:
        if t >= a: c = col
    return c

def cap_img(word, t0, fill):
    key = (word, t0)
    if key in _CAP: return _CAP[key]
    size = {1: 380, 2: 360, 3: 350, 4: 340, 5: 320, 6: 290}.get(len(word), 260)
    font = ImageFont.truetype(FONT, size)
    bb = font.getbbox(word)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad = 70
    Wc, Hc = tw + pad * 2, th + pad * 2
    gc = glow_col(t0)
    base = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
    # coloured glow
    gl = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(gl)
    d.text((pad - bb[0], pad - bb[1]), word, font=font, fill=gc + (255,), stroke_width=10, stroke_fill=gc + (255,))
    gl = gl.filter(ImageFilter.GaussianBlur(18))
    base = Image.alpha_composite(base, gl)
    # dark drop shadow
    sh = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.text((pad - bb[0] + 6, pad - bb[1] + 9), word, font=font, fill=(0, 0, 0, 190), stroke_width=9, stroke_fill=(0, 0, 0, 190))
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    halo = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(halo)
    d.text((pad - bb[0], pad - bb[1]), word, font=font, fill=(8, 4, 14, 150), stroke_width=22, stroke_fill=(8, 4, 14, 150))
    halo = halo.filter(ImageFilter.GaussianBlur(22))
    base = Image.alpha_composite(base, halo)
    base = Image.alpha_composite(base, sh)
    tx = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0)); d = ImageDraw.Draw(tx)
    d.text((pad - bb[0], pad - bb[1]), word, font=font, fill=(255, 255, 255, 255), stroke_width=7, stroke_fill=(12, 10, 18, 255))
    if fill == "gold":
        g = np.array(tx).astype(np.float32)
        yy = np.linspace(0, 1, Hc)[:, None]
        grad = np.stack([np.full_like(yy, 255), 236 - 70 * yy, 150 - 110 * yy], -1)
        inner = (g[..., 0] > 200) & (g[..., 3] > 200)
        for c in range(3): g[..., c] = np.where(inner, np.broadcast_to(grad[..., c], inner.shape), g[..., c])
        tx = Image.fromarray(g.astype(np.uint8))
    base = Image.alpha_composite(base, tx)
    arr = np.array(base).astype(np.float32) / 255
    _CAP[key] = arr
    return arr

def apply_caption(x, t, s):
    if OPT["mode"] == "rough" or OPT["nocaps"]: return x
    for c in E["captions"]:
        if not (c["t0"] <= t < c["t1"]): continue
        img = cap_img(c["w"], c["t0"], c.get("fill"))
        d = t - c["t0"]
        sc = 1.0 + 0.22 * math.exp(-d / 0.05) if d < 0.4 else 1.0
        alpha = min(1.0, d / 0.034 + 0.5)
        tail = c["t1"] - t
        if tail < 0.067 and c["t1"] - c["t0"] > 0.5: alpha *= max(0, tail / 0.067)
        rot = 0.0; dx = dy = 0.0
        mv = c.get("move")
        if mv == "bow": rot = -10 * smooth(d / 0.6); dy = 40 * smooth(d / 0.6)
        if mv == "bounce":
            per = 0.5094; ph = ((t - 17.695) % per) / per
            sc *= 1 + 0.06 * math.exp(-ph * 6)
        if mv == "shake":
            e = env(t, 32.39, 0, 0.15); dx = math.sin(t * 70) * 26 * e; dy = math.cos(t * 55) * 18 * e
            sc *= 1 + 0.25 * e
        cx = s.get("cap_x", 0.5) * W + dx; cy = s.get("cap_y", 0.8) * H + dy
        h0, w0 = img.shape[:2]
        M = cv2.getRotationMatrix2D((w0 / 2, h0 / 2), rot, sc)
        M[0, 2] += cx - w0 / 2; M[1, 2] += cy - h0 / 2
        lay = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        a = lay[..., 3:4] * alpha
        x = x * (1 - a) + lay[..., :3] * a
    return x

# ------------------------------------------------------------------ frame pipeline
def grade_amount(s, t):
    if "gk" in s: return interp_keys(t, s["gk"], ease=False)[0]
    return 1.0

def finish(x, t):
    if OPT["mode"] == "rough": return x
    # film grain in the aftermath
    if t >= 32.933:
        n = np.random.default_rng(int(t * 1000)).normal(0, 0.018, (H // 2, W // 2, 1)).astype(np.float32)
        x = x + cv2.resize(n, (W, H))[..., None]
    # end fade after the last word
    if t > 37.2: x = x * (1 - smooth((t - 37.2) / 0.4))
    return x

def render_shot(args):
    si, out_path, frange = args
    global SEAM
    if SEAM is None: SEAM = make_seam()
    s = E["shots"][si]
    f0, f1 = max(s["f0"], frange[0]), min(s["f1"], frange[1])
    if f0 >= f1: return None
    src = SRC[s["src"]]
    sfps = {"PU": 60000 / 1001}.get(s["src"], 60.0)
    times = [interp_keys(f / FPS, s["time"], ease=False)[0] for f in range(f0, f1)]
    need = [int(round(tt * sfps)) for tt in times]
    first = min(need); last = max(need)
    seg0 = first / sfps - 0.002
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{seg0:.4f}", "-i", src, "-frames:v", str(last - first + 3),
           "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "fast", "-crf", "9", "-pix_fmt", "yuv444p", out_path], stdin=subprocess.PIPE)
    cur_idx = first - 1; cur = None; fsz = W * H * 3
    for f, idx in zip(range(f0, f1), need):
        while cur_idx < idx:
            buf = p.stdout.read(fsz)
            if len(buf) < fsz: break
            cur = np.frombuffer(buf, np.uint8).reshape(H, W, 3); cur_idx += 1
        t = f / FPS
        x = cur.astype(np.float32) / 255
        x = camera(x, s, t)
        if s.get("gamma"): x = np.power(x, 1 / s["gamma"])
        x = look(x, s["grade"], grade_amount(s, t), t)
        x = apply_seam(x, t)
        x = apply_hits(x, t)
        x = finish(x, t)
        x = apply_caption(x, t, s)
        enc.stdin.write((np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    p.stdout.close(); p.wait(); enc.stdin.close(); enc.wait()
    return out_path

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["rough", "final"])
    ap.add_argument("--alt", default="split", choices=["split", "shatter"]); ap.add_argument("--nocaps", action="store_true")
    ap.add_argument("--frames", default=None); ap.add_argument("--out", default=None); ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--no720", action="store_true")
    a = ap.parse_args()
    OPT.update(mode=a.mode, alt=a.alt, nocaps=a.nocaps)
    fr = (0, N)
    if a.frames: fr = tuple(int(v) for v in a.frames.split(":"))
    tag = a.out or (a.mode if a.alt == "split" else f"{a.mode}-{a.alt}") + ("-nocaps" if a.nocaps else "")
    work = os.path.join(HERE, "work", "parts-" + tag); os.makedirs(work, exist_ok=True)
    jobs = [(i, os.path.join(work, f"s{i:02d}.mkv"), fr) for i in range(len(E["shots"]))]
    with ProcessPoolExecutor(a.jobs, initializer=_init, initargs=(dict(OPT),)) as ex:
        parts = [r for r in ex.map(render_shot, jobs) if r]
    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    mix = os.path.join(HERE, "mix.wav") if a.mode == "final" and os.path.exists(os.path.join(HERE, "mix.wav")) else os.path.normpath(os.path.join(HERE, E["song"]))
    t0, dur = fr[0] / FPS, (fr[1] - fr[0]) / FPS
    base = os.path.join(HERE, "entry" if (tag == "final" and fr == (0, N)) else os.path.join("work", tag))
    out1080 = base + "-1080.mp4"; out720 = base + ".mp4"
    common_a = ["-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", mix, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-shortest"]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst] + common_a +
                   ["-c:v", "libx264", "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", out1080], check=True)
    if not a.no720:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst] + common_a +
                       ["-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", out720], check=True)
    man = {"fps": FPS, "cuts": [s["f0"] / FPS for s in E["shots"][1:]], "hits": [{"t": h["t"]} for h in E["hits"] if h["kind"] != "none"]}
    json.dump(man, open(out720[:-4] + ".manifest.json", "w"), indent=1)
    print(out720, out1080)

def _init(opt):
    OPT.update(opt)

if __name__ == "__main__":
    main()

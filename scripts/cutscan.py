# /// script
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""List visible cuts in a video (hard cuts, including ones hidden inside source picks).
uv run --with numpy --with opencv-python-headless cutscan.py VIDEO [--start S --end E] [--thr 0.35] [--fps F]
Score = 0.5*histogram distance + 0.5*normalised mean abs pixel difference at 160x90; a cut is a local peak above thr."""
import argparse, subprocess, numpy as np, cv2
ap = argparse.ArgumentParser(); ap.add_argument("video"); ap.add_argument("--start", type=float, default=0); ap.add_argument("--end", type=float, default=None)
ap.add_argument("--thr", type=float, default=0.35); ap.add_argument("--fps", type=float, default=None); ap.add_argument("--json", default=None)
a = ap.parse_args()
fps = a.fps or eval(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", a.video]).decode().strip())
cmd = ["ffmpeg", "-nostdin", "-v", "error", "-ss", str(a.start)] + (["-t", str(a.end - a.start)] if a.end else []) + ["-i", a.video, "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
raw = subprocess.run(cmd, capture_output=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, 90, 160, 3).astype(np.float32)
sc = [0.0]
for p, q in zip(fr, fr[1:]):
    hp = cv2.calcHist([p.astype(np.uint8)], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3).ravel(); hq = cv2.calcHist([q.astype(np.uint8)], [0, 1, 2], None, [8, 8, 8], [0, 256] * 3).ravel()
    hd = 0.5 * np.abs(hp / hp.sum() - hq / hq.sum()).sum()
    md = np.abs(p - q).mean() / 80
    sc.append(0.5 * hd + 0.5 * min(md, 1.5))
sc = np.array(sc); cuts = []
for i in range(1, len(sc)):
    if sc[i] > a.thr and sc[i] >= sc[max(0, i - 2):i + 3].max():
        cuts.append((a.start + i / fps, i, float(sc[i])))
for t, i, s in cuts: print(f"{t:8.3f}  frame {i:5d}  score {s:.2f}")
if a.json:
    import json; json.dump([{"t": t, "score": s} for t, i, s in cuts], open(a.json, "w"))

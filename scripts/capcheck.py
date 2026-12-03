"""Check every caption against word timings from a speech JSON (cue words, Whisper). Prints only the caption words.
python3 capcheck.py edit.json speech.json [offset_seconds]  -> per caption: nearest same-word start minus caption t0"""
import json, sys
E = json.load(open(sys.argv[1])); S = json.load(open(sys.argv[2])); off = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
words = []
def walk(o):
    if isinstance(o, dict):
        if "start" in o and "end" in o and ("word" in o or "text" in o):
            words.append((o["start"] - off, str(o.get("word", o.get("text", ""))).strip().lower().strip(".,!?'\"")))
        for x in o.values(): walk(x)
    elif isinstance(o, list):
        for x in o: walk(x)
walk(S)
bad = 0
for c in E["captions"]:
    same = [s for s, w in words if w == c["w"].lower()]
    d = min((s - c["t0"] for s in same), key=abs) if same else None
    ok = d is not None and abs(d) <= 0.12
    bad += not ok
    print(f'{c["w"]:8s} {c["t0"]:6.3f}  {"no match" if d is None else f"{d:+.3f}"}  {"ok" if ok else "CHECK"}')
print(f"{len(E['captions'])} captions, {bad} outside 0.12 s")

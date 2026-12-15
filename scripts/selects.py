"""Make contact sheets and find visual matches by light and shape across ledger items."""
import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

from look import frame_at, grid, label, probe, scenes


def descriptor(image):
    gray = cv2.cvtColor(cv2.resize(image, (128, 72), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    light = cv2.resize(gray, (16, 9), interpolation=cv2.INTER_AREA).astype(float)
    edges = cv2.resize(cv2.Canny(gray, 50, 130), (16, 9), interpolation=cv2.INTER_AREA).astype(float)
    return np.concatenate([light.ravel(), 1.6 * edges.ravel()])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--ledger", default="footage/ledger.json")
    ap.add_argument("--out", default="selects")
    ap.add_argument("--from", dest="start", type=float, default=0)
    ap.add_argument("--span", type=float, default=120)
    ap.add_argument("--per-source", type=int, default=8)
    ap.add_argument("--match", help="ledger-key@seconds, e.g. ia-Crystals1958@45.2")
    a = ap.parse_args()
    if a.start < 0 or a.span <= 0 or not 1 <= a.per_source <= 32:
        ap.error("Use a nonnegative start, positive span and 1–32 samples per source.")
    ledger = Path(a.ledger).resolve()
    records = {e["key"]:e for e in json.loads(ledger.read_text(encoding="utf-8")) if e["kind"] != "audio"}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if set(a.keys) - set(records):
        ap.error("Choose image or video keys from the ledger.")
    def path(key):
        return str(ledger.parent.parent / records[key]["file"])
    def grab(key, t):
        frame = frame_at(path(key), t, 320)
        if frame is None:
            sys.exit(f"Cannot read {key} at {t}s.")
        return frame
    target = None
    if a.match:
        anchor, _, when = a.match.rpartition("@")
        if anchor not in records:
            ap.error("Use --match key@seconds")
        target = descriptor(grab(anchor, float(when)))
    rows = []
    for key in a.keys or list(records)[:12]:
        if target is not None and key == anchor:
            continue
        p = path(key)
        info = probe(p)
        if info["kind"] == "image":
            times = [0.]
        else:
            end = min(info["duration"], a.start + a.span)
            if end <= a.start:
                continue
            cuts = [a.start] + [x for x in scenes(p, .3, a.start, end) if a.start < x < end] + [end]
            midpoints = [(x+y)/2 for x,y in zip(cuts,cuts[1:]) if y-x > .25]
            n = a.per_source
            if len(midpoints) > n:
                times = [midpoints[i] for i in np.linspace(0,len(midpoints)-1,n,dtype=int)]
            else:
                times = midpoints[:]
                for x in np.linspace(a.start, end, n, endpoint=False) + (end-a.start)/(2*n):
                    if len(times)<n and all(abs(x-y)>.25 for y in times):
                        times.append(float(x))
                times.sort()
        for t in times:
            img = grab(key, t)
            dist = float(np.mean(np.abs(descriptor(img)-target))) if target is not None else 0
            rows.append((dist, key, t, img))
    if not rows:
        sys.exit("No samples in that time range. Select other keys or a different start.")
    if target is not None:
        rows.sort(key=lambda row:row[0])
    index = []
    for page, start in enumerate(range(0,len(rows),12),1):
        tiles = []
        file = out / f"sheet-{page:02d}.jpg"
        for i,(dist,key,t,img) in enumerate(rows[start:start+12],start+1):
            if img.shape[0]>240:
                img = cv2.resize(img,(int(240*img.shape[1]/img.shape[0]),240),interpolation=cv2.INTER_AREA)
            tile = label(img,t)
            tiles.append(cv2.copyMakeBorder(tile,0,0,0,320-tile.shape[1],cv2.BORDER_CONSTANT))
            index.append(dict(n=i,sheet=file.name,key=key,seconds=round(t,3),title=records[key]["title"],
                              page=records[key]["page"],distance=round(dist,2) if target is not None else None))
            print(f"{i:3} {key} @ {t:.3f}")
        if not cv2.imwrite(str(file), grid(tiles, min(len(tiles),3))):
            sys.exit(f"Could not write {file}")
    (out/"index.json").write_text(json.dumps(index,indent=2),encoding="utf-8")
    print(f"{len(index)} samples in {out}. Read in rows. Smaller distance means closer light and edge layout.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Put picture and sound together into files ready to post.

  python3 deliver.py --picture picture_wide.mp4 --sound mix.wav --out "Glass that grows.mp4" --platform x
  python3 deliver.py --picture picture_square.mp4 --sound mix.wav --out gtg_square.mp4 --poster 41.5

The picture from cut.py is already final H.264, so normally it is copied, not re-encoded; only
the sound is encoded (AAC 320k). If a platform's size cap would be broken, the picture is
re-encoded once at the bitrate that fits. A film longer than the platform allows is refused,
not trimmed: cutting it down is an editing decision.
"""
import argparse
import json
import os
import subprocess
import sys

# Upload limits as of late 2026. They change: check the platform's help page before relying on them.
PLATFORMS = {
    "x": {"seconds": 140, "mb": 512, "note": "free accounts; Premium allows longer"},
    "instagram": {"seconds": 180, "mb": 1000, "note": "Reels; 9:16 fills the screen, 4:5 or 1:1 for the feed"},
    "tiktok": {"seconds": 600, "mb": 1000, "note": "9:16"},
    "linkedin": {"seconds": 600, "mb": 5000, "note": ""},
    "youtube": {"seconds": None, "mb": None, "note": ""},
    "none": {"seconds": None, "mb": None, "note": ""},
}


def info(path):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                                  capture_output=True, text=True).stdout or "{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    return float(j.get("format", {}).get("duration", 0) or 0), v


def mux(pic, snd, out, vcodec):
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", pic, "-i", snd, "-map", "0:v:0", "-map", "1:a:0"] + vcodec + [
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out + ".tmp.mp4"]
    if subprocess.run(cmd).returncode:
        sys.exit("mux failed")
    os.replace(out + ".tmp.mp4", out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--picture", required=True)
    ap.add_argument("--sound", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--platform", default="none", choices=sorted(PLATFORMS))
    ap.add_argument("--max-mb", type=float)
    ap.add_argument("--max-seconds", type=float)
    ap.add_argument("--poster", type=float, help="also save a still at this time as the poster frame")
    a = ap.parse_args()

    p = PLATFORMS[a.platform]
    max_s = a.max_seconds or p["seconds"]
    max_mb = a.max_mb or p["mb"]
    dur, v = info(a.picture)
    if max_s and dur > max_s + 0.05:
        sys.exit(f"the picture is {dur:.1f}s; {a.platform} takes {max_s}s ({p['note']}). Cut it down in the cut list, "
                 f"or deliver a separate short version.")
    copy = v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p"
    mux(a.picture, a.sound, a.out, ["-c:v", "copy"] if copy else
        ["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high"])
    size = os.path.getsize(a.out) / 2 ** 20
    if max_mb and size > max_mb:
        kbps = int((max_mb * 0.95 * 8 * 1024) / dur - 330)
        print(f"{size:.0f} MB is over {max_mb} MB: re-encoding the picture at {kbps} kb/s")
        mux(a.picture, a.sound, a.out, ["-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k",
                                         "-maxrate", f"{int(kbps * 1.5)}k", "-bufsize", f"{kbps * 3}k",
                                         "-pix_fmt", "yuv420p", "-profile:v", "high"])
        size = os.path.getsize(a.out) / 2 ** 20
    if a.poster is not None:
        poster = os.path.splitext(a.out)[0] + "_poster.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.poster), "-i", a.out, "-frames:v", "1", "-q:v", "2", poster])
        print(f"poster: {poster}")
    print(f"{a.out}: {dur:.2f}s, {size:.1f} MB, {v.get('width')}x{v.get('height')}" + (f"  ({p['note']})" if p["note"] else ""))


if __name__ == "__main__":
    main()

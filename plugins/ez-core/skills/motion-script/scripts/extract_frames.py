#!/usr/bin/env python3
"""Extract a video's frames at a set rate, with each frame's time and the scene cuts.

Writes <out>/frames/frame_00001.jpg, ... and <out>/manifest.json:

    {"video": ..., "duration": s, "width": px, "height": px, "source_fps": n,
     "fps": n, "frame_width": px, "frame_height": px,
     "frames": [{"index": 1, "file": "frames/frame_00001.jpg", "time": 0.0}, ...],
     "scene_cuts": [{"time": 2.0, "score": 29.5}, ...]}

Needs ffmpeg and ffprobe on PATH. Standard library only.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SHOWINFO = re.compile(r"\bn:\s*(\d+)\b.*?\bpts_time:\s*(-?[\d.]+)")
SCDET = re.compile(r"lavfi\.scd\.score:\s*([\d.]+),\s*lavfi\.scd\.time:\s*([\d.]+)")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def probe(video):
    res = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate:format=duration",
        "-of", "json", str(video),
    ])
    if res.returncode != 0:
        sys.exit(f"ffprobe failed: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    if not data.get("streams"):
        sys.exit(f"no video stream in {video}")
    stream = data["streams"][0]
    num, _, den = stream.get("r_frame_rate", "0/1").partition("/")
    source_fps = float(num) / float(den or 1) if float(den or 1) else 0.0
    duration = data.get("format", {}).get("duration")
    return {
        "duration": float(duration) if duration not in (None, "N/A") else 0.0,
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "source_fps": round(source_fps, 3),
    }


def scaled_size(width, height, max_size):
    """Long edge at most max_size, even sides (yuv-safe), aspect kept."""
    scale = min(1.0, max_size / max(width, height))
    w = max(2, round(width * scale / 2) * 2)
    h = max(2, round(height * scale / 2) * 2)
    return w, h


def extract(video, out, fps, max_size, quality, info):
    frames_dir = out / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    w, h = scaled_size(info["width"], info["height"], max_size)
    # Keep the first source frame at or after each 1/fps tick, unchanged, and write each one once
    # (passthrough): showinfo then reports the time of the source frame the file holds. The fps
    # filter instead can keep a later source frame than the time it gives the output frame.
    tick = f"floor(t*{fps}+1e-6)"
    keep = f"isnan(prev_selected_t)+gt({tick}\\,floor(prev_selected_t*{fps}+1e-6))"
    res = run([
        "ffmpeg", "-hide_banner", "-nostdin", "-y", "-i", str(video),
        "-vf", f"select='{keep}',scale={w}:{h},showinfo", "-fps_mode", "passthrough",
        "-q:v", str(quality), str(frames_dir / "frame_%05d.jpg"),
    ])
    if res.returncode != 0:
        sys.exit(f"ffmpeg frame extraction failed: {res.stderr.strip()[-2000:]}")
    times = {}
    for line in res.stderr.splitlines():
        if "Parsed_showinfo" not in line:
            continue
        m = SHOWINFO.search(line)
        if m:
            times[int(m.group(1))] = float(m.group(2))
    files = sorted(frames_dir.glob("frame_*.jpg"))
    frames = []
    for i, f in enumerate(files):
        t = times.get(i, i / fps)
        frames.append({"index": i + 1, "file": f"frames/{f.name}", "time": round(t, 3)})
    return frames, w, h


def scene_cuts(video, threshold):
    res = run([
        "ffmpeg", "-hide_banner", "-nostdin", "-i", str(video),
        "-vf", f"scdet=threshold={threshold}", "-an", "-f", "null", "-",
    ])
    if res.returncode != 0:
        sys.exit(f"ffmpeg scene detection failed: {res.stderr.strip()[-2000:]}")
    cuts = []
    for m in SCDET.finditer(res.stderr):
        cuts.append({"time": round(float(m.group(2)), 3), "score": round(float(m.group(1)), 3)})
    return cuts


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, required=True, help="output folder")
    ap.add_argument("--fps", type=float, default=6.0, help="frames per second to keep (default 6)")
    ap.add_argument("--max-size", type=int, default=960, help="long edge of each frame in px (default 960)")
    ap.add_argument("--quality", type=int, default=3, help="JPEG quality, 2 (best) to 31 (default 3)")
    ap.add_argument("--scene-threshold", type=float, default=10.0,
                    help="ffmpeg scdet threshold, percent of maximum change (default 10)")
    args = ap.parse_args()

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found on PATH")
    if not args.video.is_file():
        sys.exit(f"no such file: {args.video}")
    if args.fps <= 0:
        sys.exit("--fps must be above 0")

    args.out.mkdir(parents=True, exist_ok=True)
    info = probe(args.video)
    frames, w, h = extract(args.video, args.out, args.fps, args.max_size, args.quality, info)
    manifest = {
        "video": str(args.video.resolve()),
        **info,
        "fps": args.fps,
        "frame_width": w,
        "frame_height": h,
        "frames": frames,
        "scene_cuts": scene_cuts(args.video, args.scene_threshold),
    }
    path = args.out / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{len(frames)} frames, {len(manifest['scene_cuts'])} scene cuts -> {path}")


if __name__ == "__main__":
    main()

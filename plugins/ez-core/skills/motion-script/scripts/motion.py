# /// script
# requires-python = ">=3.10"
# dependencies = ["opencv-python-headless>=4.10", "numpy>=1.26"]
# ///
"""Measure the motion between a video's consecutive frames with OpenCV.

Reads the manifest.json that extract_frames.py wrote and writes motion.json
beside it (or --out):

    {"convention": {...}, "analysis_size": [w, h],
     "pairs": [{"from": t0, "to": t1, "cut": false, "scale": 1.02, "rotation": 0.0,
                "shift_x": -0.01, "shift_y": 0.0, "luma": 0.42, "luma_change": -0.05,
                "elements": [{"bbox": [x, y, w, h], "dx": 0.05, "dy": 0.0}]}, ...],
     "events": [{"type": "zoom_in", "start": 0.0, "end": 2.0, "amount": 1.25}, ...]}

Run it with uv, which fetches OpenCV and NumPy for this script only:

    uv run motion.py <out>/manifest.json
"""

import argparse
import itertools
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ANALYSIS_LONG_EDGE = 480

CONVENTION = {
    "coordinates": "x, y, w, h and shifts are fractions of the frame width and height; x grows right, y grows down",
    "scale": "content scale from one frame to the next: above 1 means the picture grows (zoom in)",
    "shift": "how far the frame centre's content moved between the two frames",
    "pan": "pan_right means the view moves right, so the content moves left; pan_down: the content moves up",
    "element": "a region that moves against the background, measured after the background's own motion is removed",
    "fade": "fade_out: the picture gets darker, fade_in: it gets brighter, with its structure unchanged",
    "extent": "width and height of the box around the tracked points that follow the measured motion",
    "fit_share": "share of the tracked points within half a pixel of the measured motion",
    "still_share": "share of the tracked points that moved less than half a pixel",
    "background_still": "the measured motion is not the whole picture's: the points that follow it span too little "
                        "of the frame, or it fits hardly more points than no motion at all (a word or a bar on "
                        "a flat background); the background is taken as still and what moved is an element",
    "fade_share": "share of the frame's grid cells that got darker (fade out) or brighter (fade in), "
                  "after the whole picture's motion is removed",
}

# Per-pair thresholds, for frames a few hundredths of a second to a fraction of a second apart.
ZOOM_EPS = 0.004        # |scale - 1| above this is a zoom
PAN_EPS = 0.004         # centre shift above this fraction of the frame is a pan
FADE_EPS = 0.02         # mean luma change above this (0..1 scale) is a fade
ELEMENT_DIFF = 25       # grey levels of difference that count as change
ELEMENT_MIN_AREA = 0.004  # smallest element, fraction of the frame area
ELEMENT_MOVE_EPS = 0.004  # element shift above this fraction of the frame is a move
MIN_INLIERS = 0.5        # share of tracked points that must follow the background for a zoom or pan
EDGE_MARGIN = 0.1        # an element whose first region starts this close to an edge enters from it
GRID = 6                 # the frame is split into GRID x GRID cells for the fade share
MIN_EXTENT = 0.2         # the points that follow a zoom or pan span at least this share of the width and the height,
MIN_SPAN = 0.5           # and at least this share of one of them
MIN_GAIN = 0.3           # and the motion fits this share more points than no motion does
RANSAC_PX = 1.5          # a point within this many pixels of a motion follows it, for RANSAC
FIT_PX = 0.5             # a point within this many pixels fits a motion, for the comparison with no motion
FADE_CELL_EPS = 0.01     # mean luma change of one cell (0..1) that counts as darker or brighter
MIN_FADE_SHARE = 0.6     # share of cells that must change the same way for a fade


def load_gray(path, size):
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        sys.exit(f"cannot read frame {path}")
    return cv2.resize(img, size, interpolation=cv2.INTER_AREA)


def normalized(img):
    """Same picture at a fixed mean and contrast, so a fade does not look like motion."""
    f = img.astype(np.float32)
    std = float(f.std())
    if std < 1:
        return img
    return np.clip((f - float(f.mean())) / std * 50 + 128, 0, 255).astype(np.uint8)


def global_motion(a, b):
    """Similarity transform (scale, rotation, shift) of the content from a to b.

    Returns (matrix, inlier ratio, points in a, points in b, outlier mask) or None.
    """
    pts = cv2.goodFeaturesToTrack(a, maxCorners=800, qualityLevel=0.01, minDistance=5)
    if pts is None or len(pts) < 8:
        return None
    # A first guess of the shift by phase correlation keeps fast pans trackable.
    win = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    (gx, gy), _ = cv2.phaseCorrelate(a.astype(np.float32), b.astype(np.float32), win)
    guess = (pts + np.array([gx, gy], np.float32)).astype(np.float32)
    nxt, status, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, guess, winSize=(21, 21), maxLevel=4,
                                              flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
    good = status.reshape(-1) == 1
    if good.sum() < 8:
        return None
    p0, p1 = pts[good].reshape(-1, 2), nxt[good].reshape(-1, 2)
    m, inliers = cv2.estimateAffinePartial2D(p0, p1, method=cv2.RANSAC, ransacReprojThreshold=RANSAC_PX)
    if m is None:
        return None
    inl = inliers.reshape(-1).astype(bool)
    return m, float(inl.mean()), p0, p1, ~inl


IDENTITY = np.array([[1, 0, 0], [0, 1, 0]], np.float32)


def extent(points, w, h):
    """Width and height of the box around the points, as fractions of the frame."""
    if len(points) < 2:
        return 0.0, 0.0
    return float(np.ptp(points[:, 0])) / w, float(np.ptp(points[:, 1])) / h


def still(gm):
    """The same tracking with the background taken as still: every point that moved is an outlier."""
    _, inl, p0, p1, _ = gm
    moved = np.hypot(*(p1 - p0).T) > RANSAC_PX
    return IDENTITY, inl, p0, p1, moved


def fade_share(a, b, m, w, h):
    """Share of the cells that got darker and that got brighter, a's content aligned on b."""
    aligned = cv2.warpAffine(a, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    valid = cv2.warpAffine(np.full((h, w), 255, np.uint8), m, (w, h), flags=cv2.INTER_NEAREST) > 0
    darker = brighter = cells = 0
    for i in range(GRID):
        for j in range(GRID):
            ys, xs = slice(i * h // GRID, (i + 1) * h // GRID), slice(j * w // GRID, (j + 1) * w // GRID)
            v = valid[ys, xs]
            if v.mean() < 0.5:
                continue
            cells += 1
            d = (float(b[ys, xs][v].mean()) - float(aligned[ys, xs][v].mean())) / 255
            darker += d < -FADE_CELL_EPS
            brighter += d > FADE_CELL_EPS
    return (darker / cells, brighter / cells) if cells else (0.0, 0.0)


def describe_transform(m, w, h):
    scale = float(np.hypot(m[0, 0], m[1, 0]))
    rotation = float(np.degrees(np.arctan2(m[1, 0], m[0, 0])))
    cx, cy = w / 2, h / 2
    nx = m[0, 0] * cx + m[0, 1] * cy + m[0, 2]
    ny = m[1, 0] * cx + m[1, 1] * cy + m[1, 2]
    return scale, rotation, float((nx - cx) / w), float((ny - cy) / h)


def moving_elements(a, b, gm, w, h):
    """Regions that change after the background motion is removed, with their own shift.

    The region comes from the difference of the aligned frames; its shift is the median
    flow of the tracked points inside it that do not follow the background.
    """
    m, _, p0, p1, outliers = gm
    aligned = cv2.warpAffine(a, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    valid = cv2.warpAffine(np.full((h, w), 255, np.uint8), m, (w, h), flags=cv2.INTER_NEAREST)
    valid = cv2.erode(valid, np.ones((9, 9), np.uint8)) > 0  # leave out content revealed at the edges
    diff = cv2.absdiff(aligned, b)
    mask = ((diff > ELEMENT_DIFF) & valid).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count <= 1:
        return []
    # Each outlier point's own motion, after the background motion is taken out.
    bg = (np.hstack([p0, np.ones((len(p0), 1), np.float32)]) @ m.T)
    own = p1 - bg
    elements = []
    for i in range(1, count):
        x, y, bw, bh, area = stats[i]
        if area < ELEMENT_MIN_AREA * w * h:
            continue
        idx = []
        for j in np.flatnonzero(outliers):
            for px, py in (p0[j], p1[j]):
                ix, iy = round(px), round(py)
                if 0 <= ix < w and 0 <= iy < h and labels[iy, ix] == i:
                    idx.append(j)
                    break
        if len(idx) >= 2:
            dx, dy = (float(v) for v in np.median(own[idx], axis=0))
        else:
            dx = dy = 0.0
        elements.append({
            "bbox": [round(x / w, 3), round(y / h, 3), round(bw / w, 3), round(bh / h, 3)],
            "dx": round(dx / w, 4),
            "dy": round(dy / h, 4),
            "points": len(idx),
        })
    return elements


def in_cut(t0, t1, cuts):
    return any(t0 < c <= t1 + 1e-6 for c in cuts)


def measure(manifest, base):
    frames = manifest["frames"]
    fw, fh = manifest["frame_width"], manifest["frame_height"]
    k = min(1.0, ANALYSIS_LONG_EDGE / max(fw, fh))
    w, h = max(16, int(fw * k)), max(16, int(fh * k))
    cuts = [c["time"] for c in manifest.get("scene_cuts", [])]
    pairs = []
    prev = load_gray(base / frames[0]["file"], (w, h)) if frames else None
    for f0, f1 in itertools.pairwise(frames):
        cur = load_gray(base / f1["file"], (w, h))
        luma0, luma1 = float(prev.mean()) / 255, float(cur.mean()) / 255
        flagged = in_cut(f0["time"], f1["time"], cuts)
        pair = {"from": f0["time"], "to": f1["time"], "cut": flagged, "scdet_cut": flagged,
                "luma": round(luma1, 4), "luma_change": round(luma1 - luma0, 4)}
        a, b = normalized(prev), normalized(cur)
        gm = global_motion(a, b)
        if gm is None:
            pair.update({"scale": None, "rotation": None, "shift_x": None, "shift_y": None,
                         "inliers": 0.0, "extent": [0.0, 0.0], "fit_share": 0.0, "still_share": 0.0,
                         "background_still": False, "elements": []})
            m = IDENTITY
        else:
            m, inl, p0, p1, outliers = gm
            # A cut is a pair ffmpeg's scene score flags that the background does not track
            # through: fast pans trip the score, and a wipe or a fast-growing shape loses the
            # tracked points without being a new shot.
            pair["cut"] = flagged and inl < MIN_INLIERS
            ex, ey = extent(p0[~outliers], w, h)
            predicted = np.hstack([p0, np.ones((len(p0), 1), np.float32)]) @ m.T
            fit = float((np.hypot(*(p1 - predicted).T) <= FIT_PX).mean())
            stood = float((np.hypot(*(p1 - p0).T) <= FIT_PX).mean())
            # Points on a word or a bar over a flat background follow that element, not the picture:
            # they span a small part of the frame, or the motion fits them hardly better than no motion.
            sc, r, sx, sy = describe_transform(m, w, h)
            moves = abs(sc - 1) > ZOOM_EPS or abs(sx) > PAN_EPS or abs(sy) > PAN_EPS
            bg_still = moves and (min(ex, ey) < MIN_EXTENT or max(ex, ey) < MIN_SPAN or fit - stood < MIN_GAIN)
            if bg_still:
                gm = still(gm)
                m = IDENTITY
                sc, r, sx, sy = 1.0, 0.0, 0.0, 0.0
            pair.update({"scale": round(sc, 4), "rotation": round(r, 3), "shift_x": round(sx, 4),
                         "shift_y": round(sy, 4), "inliers": round(inl, 3), "extent": [round(ex, 3), round(ey, 3)],
                         "fit_share": round(fit, 3), "still_share": round(stood, 3), "background_still": bg_still,
                         "elements": [] if pair["cut"] else moving_elements(a, b, gm, w, h)})
        dark, bright = (0.0, 0.0) if pair["cut"] else fade_share(prev, cur, m, w, h)
        pair.update({"darker_share": round(dark, 3), "brighter_share": round(bright, 3)})
        pairs.append(pair)
        prev = cur
    return pairs, [w, h]


def pair_labels(p):
    """The global labels of one pair: zoom, pan and fade."""
    labels = []
    if p["cut"]:
        return labels
    # A fade changes most of the picture the same way, with its structure kept (the points still track,
    # unless the frame has none to track, as a black one); a word or a bar appearing changes only its
    # own place, and a wipe or a shape that covers the picture loses the points.
    kept = p.get("scale") is None or p.get("inliers", 0) >= MIN_INLIERS
    if kept and p["luma_change"] < -FADE_EPS and p.get("darker_share", 0) >= MIN_FADE_SHARE:
        labels.append("fade_out")
    elif kept and p["luma_change"] > FADE_EPS and p.get("brighter_share", 0) >= MIN_FADE_SHARE:
        labels.append("fade_in")
    if p.get("scale") is None or p.get("background_still") or p.get("inliers", 0) < MIN_INLIERS:
        return labels
    if p["scale"] > 1 + ZOOM_EPS:
        labels.append("zoom_in")
    elif p["scale"] < 1 - ZOOM_EPS:
        labels.append("zoom_out")
    if p["shift_x"] < -PAN_EPS:
        labels.append("pan_right")
    elif p["shift_x"] > PAN_EPS:
        labels.append("pan_left")
    if p["shift_y"] < -PAN_EPS:
        labels.append("pan_down")
    elif p["shift_y"] > PAN_EPS:
        labels.append("pan_up")
    return labels


def runs(pairs, label):
    """Consecutive pairs that carry the label, one gap pair allowed."""
    out, start, end, gap = [], None, None, 0
    for i, p in enumerate(pairs):
        if label in pair_labels(p):
            if start is None:
                start = i
            end, gap = i, 0
        elif start is not None:
            gap += 1
            if gap > 1 or p["cut"]:
                out.append((start, end))
                start, gap = None, 0
    if start is not None:
        out.append((start, end))
    return out


def element_direction(dx, dy):
    if abs(dx) >= abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


def element_events(pairs):
    """Chain each pair's main moving element into slides with one direction."""
    events, cur = [], None
    for p in pairs:
        moving = [e for e in p.get("elements", [])
                  if np.hypot(e["dx"], e["dy"]) > ELEMENT_MOVE_EPS]
        best = max(moving, key=lambda e: e["bbox"][2] * e["bbox"][3], default=None)
        if best is None or p["cut"]:
            if cur:
                events.append(cur)
                cur = None
            continue
        d = element_direction(best["dx"], best["dy"])
        if cur and cur["direction"] == d:
            cur["end"] = p["to"]
            cur["last_bbox"] = best["bbox"]
            cur["distance"] = round(cur["distance"] + float(np.hypot(best["dx"], best["dy"])), 4)
        else:
            if cur:
                events.append(cur)
            cur = {"type": "element_move", "direction": d, "start": p["from"], "end": p["to"],
                   "first_bbox": best["bbox"], "last_bbox": best["bbox"],
                   "distance": round(float(np.hypot(best["dx"], best["dy"])), 4)}
    if cur:
        events.append(cur)
    for ev in events:
        x, y, w, h = ev["first_bbox"]
        # Its first changed region starts at the edge it comes from (within EDGE_MARGIN).
        edge = {"right": x <= EDGE_MARGIN, "left": x + w >= 1 - EDGE_MARGIN,
                "down": y <= EDGE_MARGIN, "up": y + h >= 1 - EDGE_MARGIN}[ev["direction"]]
        ev["enters_from_edge"] = bool(edge)
    return events


def events_from(pairs):
    events = []
    for label in ("zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down",
                  "fade_in", "fade_out"):
        for a, b in runs(pairs, label):
            seg = pairs[a:b + 1]
            ev = {"type": label, "start": seg[0]["from"], "end": seg[-1]["to"]}
            if label.startswith("zoom"):
                ev["amount"] = round(float(np.prod([p["scale"] for p in seg if p.get("scale")])), 3)
            elif label.startswith("pan"):
                key = "shift_x" if label in ("pan_left", "pan_right") else "shift_y"
                ev["amount"] = round(abs(sum(p[key] for p in seg if p.get(key) is not None)), 3)
            else:
                ev["luma_from"] = round(seg[0]["luma"] - seg[0]["luma_change"], 3)
                ev["luma_to"] = seg[-1]["luma"]
            events.append(ev)
    events += element_events(pairs)
    # A cut is placed on the first frame of the new shot, within one frame step.
    events += [{"type": "cut", "start": p["to"], "end": p["to"]} for p in pairs if p["cut"]]
    return sorted(events, key=lambda e: (e["start"], e["type"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest", type=Path, help="manifest.json from extract_frames.py")
    ap.add_argument("--out", type=Path, help="output file (default: motion.json beside the manifest)")
    args = ap.parse_args()
    if not args.manifest.is_file():
        sys.exit(f"no such file: {args.manifest}")
    manifest = json.loads(args.manifest.read_text())
    if len(manifest.get("frames", [])) < 2:
        sys.exit("the manifest needs at least two frames")
    base = args.manifest.parent
    pairs, size = measure(manifest, base)
    result = {"convention": CONVENTION, "analysis_size": size, "pairs": pairs,
              "events": events_from(pairs)}
    out = args.out or base / "motion.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{len(pairs)} frame pairs, {len(result['events'])} events -> {out}")


if __name__ == "__main__":
    main()

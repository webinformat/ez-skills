# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10"]
# ///
"""Check the proportions of one generated image: measure, compute, judge.

    uv run -q check_proportions.py <image> [--reference <photo> ...] [--brief <text>]
                                   [--model opus] [--out-root <folder>] [--timeout 600]

1. Copies the image and each reference photo into a new work folder (only the user can open it) and cuts four
   overlapping full-resolution tiles of each, so a model sees small figures unscaled.
2. Measures each image with one `claude -p` call (structured output): the horizon (eye level) and, for every person,
   animal and large object, the y where it stands and the y of its top in pixels, whether it stands on the same level
   ground, and its real height range in metres.
3. Computes, here and not in the model:
   - the horizon ratio of each thing on the ground: height / (base - horizon) = real height / camera height, at
     every depth; the camera height from the people and animals (median), then each implied real height;
   - the pixel ratio of things standing at the same depth as a person or animal (bases within 3 % of the frame);
   - each object kind's height relative to the people, in the image and in each reference, and whether they differ
     by more than a quarter.
   A value below 0.8 x its real minimum or above 1.25 x its real maximum is out of range.
4. Judges with one more `claude -p` call that gets the rubric (references/rubric.md), the brief, the image, its
   tiles, the references and all the numbers, checks the readings it relies on, and answers pass, fail or uncertain
   with findings per object.

Prints the report and writes result.json in the work folder. Exit 0 pass, 1 fail, 3 uncertain, 2 error.
Needs the `claude` CLI on PATH, signed in; Pillow comes from uv for this script only.
"""

import argparse
import json
import math
import os
import shutil
import stat
import statistics
import subprocess
import sys
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image

SKILL_ROOT = Path(__file__).resolve().parents[1]
RUBRIC = SKILL_ROOT / "references" / "rubric.md"

# A claude -p run reads the install's CLAUDE.md files and memory unless these are set, and its user settings bring
# the enabled plugins' hooks, skills and output style; none of them belongs in a measurement or a judgement.
# --setting-sources project leaves the user settings out; the work folder has no project settings: it is new, and
# only the user can open it.
NO_RULES = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
COMMON = ["--output-format", "json", "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "project",
          "--settings", json.dumps({"disableAllHooks": True}), "--permission-mode", "dontAsk", "--tools", "Read"]

LOW, HIGH = 0.8, 1.25  # out of range below 0.8 x the real minimum or above 1.25 x the real maximum
SAME_DEPTH = 0.03  # bases within 3 % of the frame height stand at about the same depth
REFERENCE_GAP = 0.25  # a kind's height relative to the people that differs from the reference by more than a quarter
FIT_SLACK = 0.01  # eye levels whose misfit is within this of the best one count as equally good
LIVING = ("person", "animal")
VARIABLE = ("fence", "wall", "tree", "prop", "other")  # kinds whose real height varies widely
KINDS = ["person", "animal", "eaves", "ridge", "door", "window", "fence", "wall", "furniture", "appliance", "tree",
         "vehicle", "prop", "other"]

MEASURE_SCHEMA = {
    "type": "object",
    "properties": {
        "horizonY": {
            "type": ["integer", "null"],
            "description": "y of the horizon (eye level) in pixels of the full image, or null when neither a "
                           "horizon nor converging receding lines show it",
        },
        "horizonFrom": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "kind": {"type": "string", "enum": KINDS},
                    "baseY": {"type": "integer"},
                    "topY": {"type": "integer"},
                    "onGround": {"type": "boolean"},
                    "realMinM": {"type": "number"},
                    "realMaxM": {"type": "number"},
                },
                "required": ["name", "kind", "baseY", "topY", "onGround", "realMinM", "realMaxM"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["horizonY", "horizonFrom", "items"],
    "additionalProperties": False,
}

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail", "uncertain"]},
        "objects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "status": {"type": "string", "enum": ["ok", "too big", "too small", "unclear"]},
                    "note": {"type": "string"},
                },
                "required": ["name", "status", "note"],
                "additionalProperties": False,
            },
        },
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"},
                    "defect": {"type": "string"},
                    "rule": {"type": "string"},
                    "severity": {"type": "string", "enum": ["major", "minor"]},
                },
                "required": ["location", "defect", "rule", "severity"],
                "additionalProperties": False,
            },
        },
        "checked": {"type": "string"},
    },
    "required": ["verdict", "objects", "findings", "checked"],
    "additionalProperties": False,
}

MEASURE_SYSTEM = "\n".join([
    "You measure one image for a later check of relative sizes. Answer only through the structured output.",
    ("Give the y of the horizon, the eye level of the camera: the line where level ground would meet the sky "
    "infinitely far away. It is always above the base of every object standing on the ground, also the farthest "
    "house; never put it at the bases of distant houses or fences. When hills or trees hide it, put it at the foot "
    "of the most distant hills over flat land, or where receding parallel lines on the ground (road edges, fence "
    "lines, furrows) converge; indoors, where receding horizontal lines (table edges, floorboards, window sills) "
    "converge. Say in horizonFrom what you used. If nothing shows it, give null."),
    ("List every person and animal (kind person or animal), and the large objects near them: buildings (one item for "
    "the eaves, one for the roof ridge), doors, windows, fences, walls, tables, chairs, sofas, appliances such as a "
    "television, trees, vehicles. For each, give the y where it stands on the ground or floor (baseY, its lowest "
    "point that touches the ground, the feet for a person) and the y of its top (topY), in pixels of the full image; "
    "use the tiles, whose coordinates in the full image are given, for precision. Set onGround false for anything "
    "that does not stand on the same level ground or floor (a picture on a wall, an object on a table, a person "
    "sitting on a raised seat, anything on a hill or a roof). Name each item so it can be found (\"boy, centre\", "
    "\"house behind the boy, roof ridge\")."),
    ("For each item give the range of its real height in metres (realMinM, realMaxM) for what it is: its age for a "
    "person, its kind and region for a building or object, as such things are in reality."),
])


def rule_safe(path):
    """Exit when a path that goes into a prompt or a permission rule holds a line break, another control or format
    character, or a `*`, `?`, `[` or `]`, which a permission rule reads as a wildcard or a glob."""
    bad = [c for c in str(path) if c in "*?[]" or unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp")]
    if bad:
        sys.exit(f"the path holds a line break, a control character or one of * ? [ ]: {str(path)!r}; "
                 "rename or move it, or pass another --out-root")
    return path


def own_folder(path, what, private=False):
    """Exit unless path is a real folder, not a link, that the user owns and that group and others cannot write to
    (private: that only the user can open, mode 700). Another user who can write to the out-root could put a folder of
    their own, with their own .claude/settings.json, in the work folder's place before a claude -p call starts."""
    st = os.lstat(path)
    mode = stat.S_IMODE(st.st_mode)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or (mode != 0o700 if private else mode & 0o022):
        sys.exit(f"{what} must be {'a mode-700' if private else 'a'} folder of your own, not a link, that group and "
                 f"others cannot write to: {path} (mode {mode:o}, owner {st.st_uid})")
    return path


def work_folder(root, image):
    """A new folder that only the user can open: --setting-sources project reads the runs' settings from it."""
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    own_folder(root, "--out-root")
    base = root / f"{image.stem}-{datetime.now():%Y%m%d-%H%M%S}"
    work, n = base, 1
    while True:
        try:
            work.mkdir(mode=0o700)  # fails on anything already there, a link included
            break
        except FileExistsError:
            n += 1
            work = base.with_name(f"{base.name}-{n}")
    work.chmod(0o700)  # mkdir's mode is cut by the umask
    return own_folder(rule_safe(work), "the work folder", private=True)


def prepare(src, work, label):
    """Copy one image into the work folder as PNG and cut four overlapping tiles at 60 % of each side."""
    folder = work / label
    folder.mkdir(mode=0o700)
    with Image.open(src) as im:
        im = im.convert("RGB")
        full = folder / "full.png"
        im.save(full)
        w, h = im.size
        tw, th = -(-w * 6 // 10), -(-h * 6 // 10)
        tiles = []
        for name, left, top in (("top-left", 0, 0), ("top-right", w - tw, 0),
                                ("bottom-left", 0, h - th), ("bottom-right", w - tw, h - th)):
            file = folder / f"tile-{name}.png"
            im.crop((left, top, left + tw, top + th)).save(file)
            tiles.append({"name": name, "file": file, "left": left, "top": top, "width": tw, "height": th})
    return {"label": label, "source": str(src), "file": full, "width": w, "height": h, "tiles": tiles}


def tile_lines(img):
    return [f"- {t['file']}: {t['name']} tile at full resolution, x {t['left']}-{t['left'] + t['width'] - 1}, "
            f"y {t['top']}-{t['top'] + t['height'] - 1} of the {img['width']} x {img['height']} image"
            for t in img["tiles"]]


def claude(work, model, system, prompt, schema, timeout):
    cmd = ["claude", "-p", "--model", model, "--allowedTools", f"Read(/{work}/**)",  # absolute path rule: //
           "--json-schema", json.dumps(schema), "--system-prompt", system, *COMMON]
    env = {**os.environ, **NO_RULES}
    own_folder(work, "the work folder", private=True)  # again, right before the run reads its settings there
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=work, env=env, timeout=timeout,
                           check=False)
    except subprocess.TimeoutExpired:
        return None, 0.0, f"timed out after {timeout} s"
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        return None, 0.0, (p.stderr or p.stdout).strip()[-1000:] or f"claude exited {p.returncode}"
    cost = data.get("total_cost_usd") or 0.0
    if data.get("is_error") or not data.get("structured_output"):
        return None, cost, str(data.get("result") or data.get("subtype") or p.stderr.strip())[-1000:]
    return data["structured_output"], cost, None


def measure(img, work, model, timeout):
    prompt = "\n".join([f"Image: {img['file']} ({img['width']} x {img['height']})", *tile_lines(img), "",
                        "Read all of these images, then give the horizon and the items."])
    out, cost, err = claude(work, model, MEASURE_SYSTEM, prompt, MEASURE_SCHEMA, timeout)
    if err:
        return {"error": err, "costUSD": cost}
    return {**compute(out, img["height"]), "costUSD": cost}


def mid(row):
    return (row["realMinM"] + row["realMaxM"]) / 2


def out_of_range(value, row):
    return value < row["realMinM"] * LOW or value > row["realMaxM"] * HIGH


def same_depth(rows, frame_height):
    """Things on the ground whose bases are within 3 % of the frame height of a person's or animal's stand at about
    the same depth: their pixel heights are in the ratio of their real heights, with no horizon needed."""
    pairs = []
    for p in (r for r in rows if r["onGround"] and r["kind"] in LIVING and r["heightPx"] > 0):
        for o in rows:
            if o is p or not o["onGround"] or abs(o["baseY"] - p["baseY"]) > frame_height * SAME_DEPTH:
                continue
            implied = round(o["heightPx"] / p["heightPx"] * mid(p), 2)
            pairs.append({"person": p["name"], "object": o["name"], "impliedM": implied,
                          "outOfRange": out_of_range(implied, o)})
    return pairs


def heights_at(rows, horizon_y):
    """Implied real heights with the horizon at horizon_y. On level ground with a level camera, an object's height
    divided by the distance from its base up to the horizon equals its real height divided by the camera height, at
    every depth. The camera height comes from the people and animals (the upper median of their mid real heights
    divided by their ratios; every row when there are none). Returns the camera height, its anchors, each row's
    ratio and implied height (None off the ground or at or above the horizon), and the fit cost: the sum of how far,
    in log terms, each implied height falls outside its tolerated range."""
    ratios = [r["heightPx"] / (r["baseY"] - horizon_y) if r["onGround"] and r["heightPx"] > 0
              and r["baseY"] - horizon_y > 4 else None for r in rows]
    anchors = [i for i, r in enumerate(rows) if ratios[i] and r["kind"] in LIVING]
    pool = anchors or [i for i in range(len(rows)) if ratios[i]]
    if not pool:
        return None
    camera = statistics.median_high(mid(rows[i]) / ratios[i] for i in pool)
    implied, cost = [], 0.0
    for r, ratio in zip(rows, ratios):
        value = ratio * camera if ratio else None
        implied.append(value)
        if value:
            low, high = r["realMinM"] * LOW, r["realMaxM"] * HIGH
            cost += math.log(low / value) if value < low else math.log(value / high) if value > high else 0.0
    return {"cameraM": camera, "cameraFrom": [rows[i]["name"] for i in pool], "ratios": ratios,
            "implied": implied, "cost": cost}


def fit_horizon(rows, measured_y, frame_height):
    """The eye level at which every person, animal and object on the ground comes closest to its real size: every
    horizon y from two frame heights above the image down to just above the highest base on the ground. Of the
    levels with the lowest cost, the one nearest the measured horizon (the middle of them when there is none)."""
    ground = [r for r in rows if r["onGround"] and r["heightPx"] > 0]
    if not ground:
        return None
    costs = {}
    for y in range(-2 * frame_height, min(r["baseY"] for r in ground) - 4):
        h = heights_at(ground, y)
        if h:
            costs[y] = h["cost"]
    if not costs:
        return None
    best = min(costs.values())
    band = [y for y, c in costs.items() if c <= best + FIT_SLACK]
    y = min(band, key=lambda v: abs(v - measured_y)) if measured_y is not None else band[len(band) // 2]
    return {"y": y, "cost": round(best, 2), "band": [min(band), max(band)]}


def kind_ratios(rows):
    """Each object kind's height relative to the people, from the horizon ratios (the camera height cancels out):
    the median of the kind's ratios over the median of the people's (animals when there are no people)."""
    measured = [r for r in rows if r.get("horizonRatio")]
    living = ([r["horizonRatio"] for r in measured if r["kind"] == "person"]
              or [r["horizonRatio"] for r in measured if r["kind"] == "animal"])
    if not living:
        return {}
    base = statistics.median(living)
    kinds = {}
    for r in measured:
        if r["kind"] not in LIVING:
            kinds.setdefault(r["kind"], []).append(r["horizonRatio"])
    return {k: round(statistics.median(v) / base, 2) for k, v in sorted(kinds.items())}


def compute(out, frame_height):
    rows = [{**it, "heightPx": it["baseY"] - it["topY"]} for it in out["items"]]
    measured_y, source = out["horizonY"], out["horizonFrom"]
    if measured_y is not None and any(r["onGround"] and r["baseY"] - measured_y < 6 for r in rows):
        source += " (DOUBTFUL: an object on the ground has its base at or above this horizon)"
    result = {"horizonY": measured_y, "horizonFrom": source, "items": rows,
              "sameDepth": same_depth(rows, frame_height)}
    fit = fit_horizon(rows, measured_y, frame_height)
    if not fit:
        return {**result, "note": "nothing measured on the ground: no horizon ratios", "kindToPeople": {}}
    at_fit = heights_at(rows, fit["y"])
    at_measured = heights_at(rows, measured_y) if measured_y is not None else None
    for i, r in enumerate(rows):
        if at_fit["ratios"][i]:
            r["horizonRatio"] = round(at_fit["ratios"][i], 2)
            r["impliedM"] = round(at_fit["implied"][i], 2)
            r["outOfRange"] = out_of_range(r["impliedM"], r)
        if at_measured and at_measured["implied"][i]:
            r["impliedAtMeasuredM"] = round(at_measured["implied"][i], 2)
    return {**result, "fittedHorizonY": fit["y"], "fitCost": fit["cost"], "fitBand": fit["band"],
            "cameraHeightM": round(at_fit["cameraM"], 2), "cameraFrom": at_fit["cameraFrom"],
            "kindToPeople": kind_ratios(rows)}


def compare(image_m, references):
    """Each kind's height relative to the people in the image against the same in each reference."""
    rows = []
    for ref in references:
        m = ref["measured"]
        if "error" in m:
            continue
        for kind, ratio in image_m.get("kindToPeople", {}).items():
            ref_ratio = m.get("kindToPeople", {}).get(kind)
            if ref_ratio:
                factor = ratio / ref_ratio
                rows.append({"reference": ref["label"], "kind": kind, "image": ratio, "referenceRatio": ref_ratio,
                             "off": round(factor - 1, 2), "outOfRange": abs(factor - 1) > REFERENCE_GAP,
                             "halfOrDouble": factor <= 0.5 or factor >= 2, "variesWidely": kind in VARIABLE})
    return rows


def comparison_line(c):
    return (f"{c['kind']} / people: image {c['image']}, {c['reference']} {c['referenceRatio']} ({c['off']:+.0%})"
            + (" - OFF BY MORE THAN A QUARTER" if c["outOfRange"] else "")
            + (" - HALF OR DOUBLE" if c["halfOrDouble"] else "")
            + (" (a kind whose real height varies widely)" if c["variesWidely"] else ""))


def measure_lines(m):
    if "error" in m:
        return [f"(measurement failed: {m['error']})"]
    measured = m["horizonY"] if m["horizonY"] is not None else "unknown"
    lines = [f"Measured horizon y {measured} ({m['horizonFrom']})"]
    if m.get("note"):
        lines.append(m["note"])
    else:
        fits = "every object on the ground fits it" if m["fitCost"] == 0 else \
            f"no eye level fits every object (misfit {m['fitCost']})"
        lines.append(f"Fitted eye level y {m['fittedHorizonY']} (levels as good: y {m['fitBand'][0]}-{m['fitBand'][1]}); "
                     f"{fits}; implied camera height {m['cameraHeightM']} m, from {', '.join(m['cameraFrom'])}")
    for p in m["sameDepth"]:
        lines.append(f"- same depth as {p['person']}: {p['object']} implied {p['impliedM']} m from the pixel ratio"
                     + (" - OUT OF RANGE" if p["outOfRange"] else ""))
    for r in m["items"]:
        line = (f"- {r['name']} ({r['kind']}): base y {r['baseY']}, top y {r['topY']}, {r['heightPx']} px"
                + ("" if r["onGround"] else ", not on the ground") + f"; real {r['realMinM']}-{r['realMaxM']} m")
        if r.get("impliedM") is not None:
            line += (f"; at the fitted eye level ratio {r['horizonRatio']}, implied {r['impliedM']} m"
                     + (" - OUT OF RANGE" if r["outOfRange"] else ""))
        if r.get("impliedAtMeasuredM") is not None:
            line += f"; at the measured horizon {r['impliedAtMeasuredM']} m"
        lines.append(line)
    if m.get("kindToPeople"):
        lines.append("- height relative to the people: "
                     + ", ".join(f"{k} {v}" for k, v in m["kindToPeople"].items()))
    return lines


def judge(work, model, timeout, img, refs, measured, comparison, brief):
    rubric = RUBRIC.read_text()
    system = (
        "You are an independent reviewer of the proportions in one generated image. You did not make it and you have "
        "no stake in it passing. Look for defects first; pass only when you looked and found none that the rubric "
        "counts. Read every image file named in the request before you answer. Answer only through the structured "
        f"output.\n\n{rubric}")
    files = [img["file"], *(t["file"] for t in img["tiles"]), *(r["file"] for r in refs)]
    prompt = [f"Brief: {brief or '(none: judge as a photograph or illustration of real proportions)'}", "",
              f"Image: {img['file']} ({img['width']} x {img['height']})", *tile_lines(img), "",
              ("Measurement of the image by a separate call (pixel values are its reading of the image; check the "
               "ones you rely on against the tiles; the implied real heights come from the horizon ratio at the "
               "fitted eye level, valid for things standing on the same level ground):"), *measure_lines(measured)]
    for ref in refs:
        prompt += ["", f"Reference photograph the scene was modelled on: {ref['file']}", *measure_lines(ref["measured"])]
    if comparison:
        prompt += ["", "Height relative to the people, image against reference:"]
        prompt += [f"- {comparison_line(c)}" for c in comparison]
    prompt += ["", (f"Read all {len(files)} images, then grade the proportions. In objects, give every person, animal "
                    "and large object of the measurement (and any it missed) with its status and a short note; give "
                    "each defect its location, the rubric rule it breaks and its severity. In \"checked\", name what "
                    "you inspected and any reading you corrected.")]
    return claude(work, model, system, "\n".join(prompt), JUDGE_SCHEMA, timeout)


def report(result):
    lines = [f"Verdict: {result['verdict']} - {result['image']}"]
    j = result.get("judgement") or {}
    for f in j.get("findings", []):
        lines.append(f"- [{f['severity']}] {f['location']}: {f['defect']} ({f['rule']})")
    m = result["measured"]
    if "error" not in m:
        lines += ["", "Objects:"]
        status = {o["name"]: o for o in j.get("objects", [])}
        for r in m["items"]:
            implied = (f"implied {r['impliedM']} m" + (" OUT OF RANGE" if r["outOfRange"] else "")
                       if r.get("impliedM") is not None else "not on the ground")
            o = status.pop(r["name"], None)
            judged = f"; judge: {o['status']}, {o['note']}" if o else ""
            lines.append(f"- {r['name']} ({r['kind']}): {r['heightPx']} px, {implied}, "
                         f"real {r['realMinM']}-{r['realMaxM']} m{judged}")
        for o in status.values():
            lines.append(f"- {o['name']}: judge: {o['status']}, {o['note']}")
        lines += measure_lines(m)[:2]
    lines += [f"Reference {r['label']}: measurement failed, not compared: {r['measured']['error']}"
              for r in result["references"] if "error" in r["measured"]]
    lines += [f"Reference: {comparison_line(c)}" for c in result["comparison"]]
    lines += ["", f"Cost: ${result['costUSD']:.2f} · {result['work']}/result.json"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Check the proportions of one generated image.")
    ap.add_argument("image", type=Path)
    ap.add_argument("--reference", type=Path, action="append", default=[],
                    help="a real photograph the scene was modelled on (repeat for several)")
    ap.add_argument("--brief", default="", help="what the image shows, its style, and any scale the brief asks for")
    ap.add_argument("--model", default="opus", help="model of the measurement and judge calls (default opus)")
    ap.add_argument("--out-root", type=Path, default=Path(tempfile.gettempdir()) / "check-proportions",
                    help="folder that gets the run's work folder (default: the system temp folder)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for one claude -p call (default 600)")
    args = ap.parse_args()

    if not shutil.which("claude"):
        sys.exit("claude not found on PATH")
    for f in [args.image, *args.reference]:
        if not f.is_file():
            sys.exit(f"no such file: {f}")
    out_root = args.out_root.expanduser()
    if out_root.is_symlink():  # resolve() below would follow it and hide it from own_folder
        sys.exit(f"--out-root must be a folder of your own, not a link: {out_root}")
    work = work_folder(rule_safe(out_root.resolve()), args.image)
    try:
        img = prepare(args.image, work, "image")
        refs = [prepare(r, work, f"reference-{i}") for i, r in enumerate(args.reference, 1)]
    except OSError as e:  # Pillow raises UnidentifiedImageError, an OSError, for a file that is not an image
        sys.exit(f"cannot read the image: {e}")

    with ThreadPoolExecutor(max_workers=1 + len(refs)) as pool:
        measured, *ref_measured = pool.map(lambda x: measure(x, work, args.model, args.timeout), [img, *refs])
    for ref, m in zip(refs, ref_measured):
        ref["measured"] = m
    comparison = [] if "error" in measured else compare(measured, refs)
    cost = measured["costUSD"] + sum(r["measured"]["costUSD"] for r in refs)

    judgement, error = None, measured.get("error")
    if not error:
        judgement, judge_cost, error = judge(work, args.model, args.timeout, img, refs, measured, comparison,
                                             args.brief)
        cost += judge_cost
    if error:
        verdict = "error"
    elif judgement["verdict"] == "fail" and not any(f["severity"] == "major" for f in judgement["findings"]):
        verdict = "pass"  # only minor findings: the rubric passes them
    else:
        verdict = judgement["verdict"]

    result = {"image": str(args.image), "work": str(work), "checkedAt": datetime.now().isoformat(timespec="seconds"),
              "model": args.model, "verdict": verdict, "error": error, "judgement": judgement, "measured": measured,
              "references": [{"file": r["source"], "label": r["label"], "measured": r["measured"]} for r in refs],
              "comparison": comparison, "costUSD": round(cost, 4)}
    (work / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    print(report(result) if not error else f"Verdict: error - {error}\n{work}/result.json")
    sys.exit({"pass": 0, "fail": 1, "uncertain": 3}.get(verdict, 2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Describe a video's frames run by run with the frame-describer agent, then merge the runs into a timed motion script.

Works in the folder where extract_frames.py wrote manifest.json and motion.py wrote motion.json:

    describe.py briefs   <dir>   split the frames into runs and write runs/run_NN.md, one brief per run
    describe.py describe <dir>   run each brief through `claude -p --agent ez-core:frame-describer` (Haiku),
                                 a few at a time, into runs/run_NN.txt and runs/run_NN.json
    describe.py merge    <dir>   merge every run's lines and the measured events with `claude -p --model sonnet`
                                 into script.md and summary.md
    describe.py usage    <dir>   sum the tokens and cost of every claude -p run (and run.py's runner) into usage.json
    describe.py all      <dir>   the four in that order

A run is --run-frames consecutive frames (default 12, two seconds at 6 frames a second); the next run starts on the
last frame of the one before, so every frame pair is in one run, and no run crosses a scene cut. The describer is
loaded from the plugin folder this script is in (--plugin-dir), so it is the copy next to this script.

Needs the `claude` CLI on PATH. Standard library only; run with `python3 -I`.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
SKILL_ROOT = Path(__file__).resolve().parents[1]
AGENT = "ez-core:frame-describer"
MERGE_MODEL = "sonnet"
SUMMARY_MARK = "=== SUMMARY ==="  # also written in merge.md
# A claude -p run reads the install's CLAUDE.md files and memory unless these are set, and its user settings bring
# the enabled plugins' hooks, skills and output style; none of them belongs in a describer's, the merge's or the
# runner's prompt. --setting-sources project leaves the user settings out; the work folder has no project settings:
# run.py makes it new, and only the user can open it.
NO_RULES = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
COMMON = ["--output-format", "json", "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "project",
          "--settings", json.dumps({"disableAllHooks": True})]

# motion.py's event types, in the words a viewer uses (motion.py CONVENTION: a pan names where the view moves,
# so the picture moves the other way).
PICTURE = {"pan_right": "picture moves left", "pan_left": "picture moves right",
           "pan_down": "picture moves up", "pan_up": "picture moves down"}
# Model limits in a run's modelUsage, which are not counts to add up.
NOT_SUMMED = {"contextWindow", "maxOutputTokens"}
EDGE_FROM = {"right": "left", "left": "right", "down": "top", "up": "bottom"}


def rule_safe(path):
    """Exit when a path that goes into a prompt or a permission rule holds a line break, another control or format
    character, or a `*`, `?`, `[` or `]`, which a permission rule reads as a wildcard or a glob."""
    bad = [c for c in str(path) if c in "*?[]" or unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp")]
    if bad:
        sys.exit(f"the path holds a line break, a control character or one of * ? [ ]: {str(path)!r}; "
                 "rename or move it")
    return path


def load(path):
    if not path.is_file():
        sys.exit(f"no such file: {path}")
    return json.loads(path.read_text())


def clock(t):
    return f"{t:.1f}"


def runs_of(frames, pairs, size):
    """Index ranges [a, b] of frames: at most `size` frames, overlapping by one, split at every cut."""
    cut_after = {i for i, p in enumerate(pairs) if p.get("cut")}  # pair i joins frame i and frame i + 1
    out, a = [], 0
    while a < len(frames) - 1:
        b = a
        while b < len(frames) - 1 and b - a + 1 < size and b not in cut_after:
            b += 1
        if b == a:  # a cut right after frame a: the pair is the cut itself, the next run starts after it
            a += 1
            continue
        out.append((a, b))
        a = b + 1 if b in cut_after else b
    return out


def event_words(ev):
    kind = ev["type"]
    if kind.startswith("zoom"):
        return f"{'zoom in' if kind == 'zoom_in' else 'zoom out'}, scale x{ev['amount']}"
    if kind in PICTURE:
        return f"{PICTURE[kind]} by {ev['amount']} of the frame"
    if kind.startswith("fade"):
        return f"{'fade in' if kind == 'fade_in' else 'fade out'}, brightness {ev['luma_from']} to {ev['luma_to']}"
    if kind == "element_move":
        x, y, w, h = ev["first_bbox"]
        edge = f", enters from the {EDGE_FROM[ev['direction']]} edge" if ev.get("enters_from_edge") else ""
        return (f"region at x {x} y {y} w {w} h {h} moves {ev['direction']} by {ev['distance']} of the frame{edge}")
    if kind == "cut":
        return "cut to a new shot"
    return kind


def pair_words(p):
    if p.get("cut"):
        return "cut"
    if p.get("scale") is None:
        return f"not tracked, brightness change {p['luma_change']:+.3f}"
    sx, sy = p["shift_x"], p["shift_y"]
    if p.get("background_still"):
        picture = "background still (what moved is an element, not the whole picture)"
    else:
        picture = (f"scale {p['scale']:.3f}; picture moves {'right' if sx >= 0 else 'left'} {abs(sx):.3f}, "
                   f"{'down' if sy >= 0 else 'up'} {abs(sy):.3f}")
    changed = p.get("darker_share", 0) if p["luma_change"] < 0 else p.get("brighter_share", 0)
    parts = [picture,
             f"brightness {p['luma']:.2f} ({p['luma_change']:+.3f}, {'darker' if p['luma_change'] < 0 else 'brighter'} "
             f"in {changed:.0%} of the picture)"]
    for e in p.get("elements", []):
        x, y, w, h = e["bbox"]
        parts.append(f"region x {x} y {y} w {w} h {h} moves {e['dx']:+.3f} right, {e['dy']:+.3f} down")
    return "; ".join(parts)


def briefs(work, run_frames):
    manifest, motion = load(work / "manifest.json"), load(work / "motion.json")
    frames, pairs, events = manifest["frames"], motion["pairs"], motion["events"]
    if len(pairs) != len(frames) - 1:
        sys.exit("motion.json does not match manifest.json: run motion.py again on this manifest")
    out = work / "runs"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    spans = runs_of(frames, pairs, run_frames)
    for n, (a, b) in enumerate(spans, 1):
        t0, t1 = frames[a]["time"], frames[b]["time"]
        lines = [f"# Run {n} of {len(spans)}: {clock(t0)}-{clock(t1)} s",
                 "",
                 f"Video {manifest['width']}x{manifest['height']}, frames every {1 / manifest['fps']:.3f} s.",
                 "",
                 "## Frames",
                 ""]
        lines += [f"- {clock(f['time'])} s: {(work / f['file']).resolve()}" for f in frames[a:b + 1]]
        lines += ["", "## Measured events that overlap this run", ""]
        evs = [e for e in events if e["start"] <= t1 and e["end"] >= t0]
        lines += [f"- {clock(e['start'])}-{clock(e['end'])} s: {event_words(e)}" for e in evs] or ["- none"]
        lines += ["", "## Measured motion per frame pair", ""]
        lines += [f"- {clock(p['from'])}-{clock(p['to'])} s: {pair_words(p)}" for p in pairs[a:b]]
        (out / f"run_{n:02d}.md").write_text("\n".join(lines) + "\n")
    print(f"{len(spans)} runs -> {out}")


def claude(cmd, prompt, cwd, timeout, extra_env=None):
    env = {**os.environ, **NO_RULES, **(extra_env or {})}
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd, env=env, timeout=timeout,
                           check=False)
    except subprocess.TimeoutExpired:
        return None, f"timed out after {timeout} s"
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        return None, (p.stderr or p.stdout).strip()[-1000:] or f"exit {p.returncode}"
    if data.get("is_error") or p.returncode != 0:
        return data, str(data.get("result") or p.stderr.strip()[-1000:])
    return data, None


def describe_one(brief, work, timeout):
    frames = f"Read(/{work / 'frames'}/**)"  # an absolute path rule starts with //
    cmd = ["claude", "-p", "--agent", AGENT, "--plugin-dir", str(PLUGIN_ROOT),
           "--permission-mode", "dontAsk", "--allowedTools", frames, "--tools", "Read", *COMMON]
    prompt = (f"Describe this run. The brief:\n\n{brief.read_text()}")
    data, err = claude(cmd, prompt, work, timeout)
    if data is not None:
        brief.with_suffix(".json").write_text(json.dumps(data, indent=2) + "\n")
    if err:
        return f"{brief.name}: {err}"
    brief.with_suffix(".txt").write_text(unfenced(data["result"]) + "\n")
    return None


def unfenced(text):
    """The answer without the ``` lines a model sometimes puts around it."""
    return "\n".join(line for line in text.strip().splitlines() if not line.startswith("```")).strip()


def describe(work, jobs, timeout, force):
    todo = sorted((work / "runs").glob("run_*.md"))
    if not todo:
        sys.exit("no briefs: run `describe.py briefs` first")
    if not force:
        todo = [b for b in todo if not b.with_suffix(".txt").is_file()]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        errors = [e for e in pool.map(lambda b: describe_one(b, work, timeout), todo) if e]
    print(f"{len(todo) - len(errors)} of {len(todo)} runs described")
    if errors:
        sys.exit("\n".join(errors))


def merge(work, timeout):
    texts = sorted((work / "runs").glob("run_*.txt"))
    briefs_ = sorted((work / "runs").glob("run_*.md"))
    if not texts or len(texts) != len(briefs_):
        sys.exit(f"{len(texts)} of {len(briefs_)} runs are described: run `describe.py describe` first")
    motion, manifest = load(work / "motion.json"), load(work / "manifest.json")
    parts = [(SKILL_ROOT / "references" / "merge.md").read_text(),
             f"## The video\n\n{manifest['duration']:.1f} s, {manifest['width']}x{manifest['height']}.",
             "## Measured events\n\n" + "\n".join(
                 f"- {clock(e['start'])}-{clock(e['end'])} s: {event_words(e)}" for e in motion["events"]),
             "## Describer lines, run by run"]
    for t in texts:
        parts.append(f"### {t.stem}\n\n{t.read_text().strip()}")
    cmd = ["claude", "-p", "--model", MERGE_MODEL, "--tools", "", *COMMON]
    data, err = claude(cmd, "\n\n".join(parts) + "\n", work, timeout)
    if data is not None:
        (work / "merge.json").write_text(json.dumps(data, indent=2) + "\n")
    if err:
        sys.exit(f"merge: {err}")
    script, _, summary = data["result"].partition(SUMMARY_MARK)
    (work / "script.md").write_text(unfenced(script) + "\n")
    summary = unfenced(summary)
    (work / "summary.md").write_text(summary + "\n" if summary else "")
    print(f"script -> {work / 'script.md'}; summary -> {work / 'summary.md'}" + ("" if summary else " (empty)"))


def usage(work):
    """Sum every claude -p run's usage into usage.json and return it; runner.json is the runner's own run (run.py)."""
    files = sorted((work / "runs").glob("run_*.json")) + [work / "merge.json", work / "runner.json"]
    steps = {"merge.json": "merge", "runner.json": "run"}
    models, total = {}, 0.0
    for f in files:
        if not f.is_file():
            continue
        data = json.loads(f.read_text())
        total += data.get("total_cost_usd") or 0.0
        step = steps.get(f.name, "describe")
        for model, u in (data.get("modelUsage") or {}).items():
            m = models.setdefault(model, {"steps": set(), "runs": 0})
            m["steps"].add(step)
            m["runs"] += 1
            for k, v in u.items():
                if k not in NOT_SUMMED and isinstance(v, (int, float)) and not isinstance(v, bool):
                    m[k] = round(m.get(k, 0) + v, 6)
    for m in models.values():
        m["steps"] = sorted(m["steps"])
    result = {"total_cost_usd": round(total, 6), "models": models}
    (work / "usage.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["briefs", "describe", "merge", "usage", "all"])
    ap.add_argument("dir", type=Path, help="folder with manifest.json and motion.json")
    ap.add_argument("--run-frames", type=int, default=12, help="frames per run (default 12)")
    ap.add_argument("--jobs", type=int, default=4, help="describers at a time (default 4)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds for one claude -p run (default 600)")
    ap.add_argument("--force", action="store_true", help="describe runs again that already have an answer")
    args = ap.parse_args()
    if args.run_frames < 2:
        sys.exit("--run-frames must be at least 2")
    if args.action != "briefs" and args.action != "usage" and not shutil.which("claude"):
        sys.exit("claude not found on PATH")
    work = rule_safe(args.dir.resolve())
    if args.action in ("briefs", "all"):
        briefs(work, args.run_frames)
    if args.action in ("describe", "all"):
        describe(work, args.jobs, args.timeout, args.force or args.action == "all")
    if args.action in ("merge", "all"):
        merge(work, args.timeout)
    if args.action in ("usage", "all"):
        print(json.dumps(usage(work), indent=2))


if __name__ == "__main__":
    main()

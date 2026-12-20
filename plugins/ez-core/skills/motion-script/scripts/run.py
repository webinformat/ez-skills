#!/usr/bin/env python3
"""Make the motion script of one video in the motion-script-runner agent and print its answer.

    run.py <video> [--out-root <folder>] [--fps <n>] [--run-frames <n>] [--jobs <n>]

Checks the tools, makes a new work folder, <out-root>/<video name>-<YYYYMMDD-HHMM>, and starts the runner
(agents/motion-script-runner.md) with `claude -p` and the flags describe.py gives its runs: no CLAUDE.md files, rules,
memory, hooks or user settings of the session that starts it. The runner runs extract_frames.py, motion.py and
`describe.py all` in the work folder and answers the script, the cost and the unread frames. This script then adds
the runner's own run to usage.json and prints the answer and one line with the runner's cost and the new total.

Standard library only; run with `python3 -I`.
"""

import argparse
import json
import shlex
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the plugin folder
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I leaves the script's own folder off sys.path
import describe  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
RUNNER = "ez-core:motion-script-runner"
TOOLS = ("ffmpeg", "ffprobe", "uv", "claude")
# The Bash tool's timeout, so `describe.py all` is not cut off after the default two minutes.
LONG_BASH = {"BASH_DEFAULT_TIMEOUT_MS": "900000", "BASH_MAX_TIMEOUT_MS": "1800000"}


def work_folder(root, video):
    """A new folder that only the user can open: --setting-sources project reads the runs' settings from it."""
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = root / f"{video.stem}-{datetime.now():%Y%m%d-%H%M}"
    work, n = base, 1
    while True:
        try:
            work.mkdir(mode=0o700)  # fails on anything already there, a link included
            break
        except FileExistsError:
            n += 1
            work = base.with_name(f"{base.name}-{n}")
    work.chmod(0o700)  # mkdir's mode is cut by the umask
    return work


def commands(video, work, args):
    q = lambda p: shlex.quote(str(p))  # noqa: E731
    describe_py = f"python3 -I {q(SCRIPTS / 'describe.py')}"
    run = [f"python3 -I {q(SCRIPTS / 'extract_frames.py')} {q(video)} --out {q(work)} --fps {args.fps:g}",
           f"uv run -q {q(SCRIPTS / 'motion.py')} {q(work / 'manifest.json')}",
           f"{describe_py} all {q(work)} --run-frames {args.run_frames} --jobs {args.jobs}"]
    retry = [f"{describe_py} describe {q(work)} --jobs {args.jobs}",
             f"{describe_py} merge {q(work)}",
             f"{describe_py} usage {q(work)}"]
    # A Bash rule with no * allows only that exact command; describe.rule_safe keeps every *, ?, [ and ] out of the
    # paths.
    allowed = [f"Bash({c})" for c in run + retry] + [f"Read(/{work}/**)"]  # an absolute path rule starts with //
    return run, retry, allowed


def prompt(video, work, run, retry):
    lines = [f"Video: {video}", f"Work folder: {work}", "", "Commands, in order:", ""]
    lines += [f"{i}. {c}" for i, c in enumerate(run, 1)]
    lines += ["", "Retry of the runs that failed, then the merge and the usage, in order:", ""]
    lines += [f"{i}. {c}" for i, c in enumerate(retry, 1)]
    lines += ["", f"Files to read when the commands have ended: {work / 'script.md'}, {work / 'usage.json'}"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video", type=Path)
    ap.add_argument("--out-root", type=Path, default=Path(tempfile.gettempdir()) / "motion-script",
                    help="folder that gets the run's work folder (default: <system temp>/motion-script)")
    ap.add_argument("--fps", type=float, default=6.0, help="frames per second to keep (default 6)")
    ap.add_argument("--run-frames", type=int, default=12, help="frames per describer run (default 12)")
    ap.add_argument("--jobs", type=int, default=4, help="describers at a time (default 4)")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds for the runner's whole run (default 1800)")
    args = ap.parse_args()
    missing = [t for t in TOOLS if not shutil.which(t)]
    if missing:
        sys.exit(f"not found on PATH: {', '.join(missing)}")
    video = describe.rule_safe(args.video.expanduser().resolve())
    if not video.is_file():
        sys.exit(f"no such file: {args.video}")
    if args.fps <= 0 or args.run_frames < 2 or args.jobs < 1:
        sys.exit("--fps must be above 0, --run-frames at least 2 and --jobs at least 1")
    work = work_folder(describe.rule_safe(args.out_root.expanduser().resolve()), video)
    run, retry, allowed = commands(video, work, args)
    cmd = ["claude", "-p", "--agent", RUNNER, "--plugin-dir", str(describe.PLUGIN_ROOT),
           "--permission-mode", "dontAsk", "--tools", "Bash,Read", "--allowedTools", *allowed, *describe.COMMON]
    data, err = describe.claude(cmd, prompt(video, work, run, retry), work, args.timeout, LONG_BASH)
    if data is not None:
        (work / "runner.json").write_text(json.dumps(data, indent=2) + "\n")
    if err:
        sys.exit(f"runner: {err}\nwork folder: {work}")
    print(data["result"].strip())
    total = describe.usage(work)
    models = ", ".join(data.get("modelUsage") or {}) or "no model"
    print(f"\nRunner ({models}): ${data.get('total_cost_usd') or 0:.4f}; "
          f"total with the runner: ${total['total_cost_usd']:.4f}")


if __name__ == "__main__":
    main()

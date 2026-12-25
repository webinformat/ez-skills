#!/usr/bin/env python3
"""Make the motion script of one video in the motion-script-runner agent and print its answer.

    run.py <video file or http(s) URL> [--out-root <folder>] [--fps <n>] [--run-frames <n>] [--jobs <n>]
           [--save] [--examples-command <command>] [--examples-step]

A URL is first downloaded with yt-dlp (one video, no cookies) into <out-root>/downloads. Checks the tools, makes a
new work folder, <out-root>/<video name>-<YYYYMMDD-HHMM>, and starts the runner
(agents/motion-script-runner.md) with `claude -p` and the flags describe.py gives its runs: no CLAUDE.md files, rules,
memory, hooks or user settings of the session that starts it. The runner runs extract_frames.py, motion.py and
`describe.py all` in the work folder and answers only whether they worked. This script then prints the script, the
summary, the cost and the unread frames itself, from script.md, summary.md and usage.json, adds the runner's own run
to usage.json and prints one line with the runner's cost and the new total. After a failed run it prints the runner's
answer, its `Failed:` line and the message, in their place.

--save also saves the run as an example (save.py), here and not in the runner, after the answer is printed. A video
saved before is not run again: the command prints where it is saved and stops.

Standard library only; run with `python3 -I`.
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ in the plugin folder
sys.path.insert(0, str(Path(__file__).resolve().parent))  # python3 -I leaves the script's own folder off sys.path
import describe  # noqa: E402
import save  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
RUNNER = "ez-core:motion-script-runner"
TOOLS = ("ffmpeg", "ffprobe", "uv", "claude")
DOWNLOAD_TIMEOUT = 900  # seconds for yt-dlp
# The Bash tool's timeout, so `describe.py all` is not cut off after the default two minutes.
LONG_BASH = {"BASH_DEFAULT_TIMEOUT_MS": "900000", "BASH_MAX_TIMEOUT_MS": "1800000"}
MOTION_LINE = re.compile(r"\d+:\d\d\.\d-\d+:\d\d\.\d\s")  # the line form merge.md asks for
UNREAD = "Unread:"  # starts a script.md line that names a frame no describer could read; also written in merge.md
FAILED = "Failed:"  # starts the runner's answer after a failed command; also written in motion-script-runner.md


def own_folder(path, what, private=False):
    """Exit unless path is a real folder, not a link, that the user owns and that group and others cannot write to
    (private: that only the user can open, mode 700). Another user who can write to the out-root could put a folder of
    their own, with their own .claude/settings.json, in the work folder's place before the runner starts."""
    st = os.lstat(path)
    mode = stat.S_IMODE(st.st_mode)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or (mode != 0o700 if private else mode & 0o022):
        sys.exit(f"{what} must be {'a mode-700' if private else 'a'} folder of your own, not a link, that group and "
                 f"others cannot write to: {path} (mode {mode:o}, owner {st.st_uid})")
    return path


def download(url, root):
    """Download the one video at an http(s) URL with yt-dlp into <root>/downloads and return its file and its
    source (save.source_of)."""
    if not shutil.which("yt-dlp"):
        sys.exit("not found on PATH: yt-dlp (needed for a URL)")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    own_folder(root, "--out-root")
    folder = root / "downloads"
    folder.mkdir(mode=0o700, exist_ok=True)
    own_folder(folder, "the downloads folder")
    cmd = [*save.YTDLP, "--force-overwrites",
           "-f", "bv*[height<=1080]+ba/bv*[height<=1080]/b", "--merge-output-format", "mp4",
           "-P", str(folder), "-o", "%(extractor)s-%(id)s.%(ext)s",
           "--print", f"after_move:{save.FACTS}", "--print", "after_move:filepath", "--", url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=DOWNLOAD_TIMEOUT)
    except subprocess.TimeoutExpired:
        sys.exit(f"download failed: yt-dlp took more than {DOWNLOAD_TIMEOUT} s: {url}")
    lines = p.stdout.strip().splitlines()
    if p.returncode != 0 or len(lines) < 2:
        sys.exit(f"download failed: yt-dlp {url}\n{(p.stderr or p.stdout).strip()[-1000:]}")
    try:
        facts = json.loads(lines[-2])
    except ValueError:
        sys.exit(f"download failed: yt-dlp {url} printed no facts about the video")
    return Path(lines[-1]), save.source_of(facts, url)


def work_folder(root, video):
    """A new folder that only the user can open: --setting-sources project reads the runs' settings from it."""
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    own_folder(root, "--out-root")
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
    return "\n".join(lines) + "\n"


def report(video, work, usage):
    """The run's answer from its files: the first line, the whole script, the summary, the cost and the unread frames.
    usage is describe.usage's result without the runner's own run, which has its own line."""
    script, summary = save.outputs(work)
    lines = script.splitlines()
    motions = sum(1 for line in lines if MOTION_LINE.match(line))
    models = ", ".join(f"{model} ${m.get('costUSD', 0):.4f} {' + '.join(m['steps'])}"
                       for model, m in usage["models"].items())
    parts = [f"{video.name}: {motions} motions, {work / 'script.md'}",
             f"```text\n{script}\n```",
             summary or "Summary: none",
             f"Cost: ${usage['total_cost_usd']:.4f} ({models})"]
    unread = [line for line in lines if line.startswith(UNREAD)]
    if unread:
        parts.append("\n".join(unread))
    return "\n\n".join(parts)


def find_example(args, video, source):
    """The video's example, why it cannot be saved, and whether it is saved already. An error is not raised: the
    script is still made and shown."""
    try:
        example = save.Example(save.required_command(args.examples_command), video, source,
                               save.wants_step(args.examples_step))
        return example, None, example.is_saved()
    except save.NotSaved as error:
        return None, error, False


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video", help="the video file, or an http(s) URL of one")
    ap.add_argument("--out-root", type=Path, default=Path(tempfile.gettempdir()) / "motion-script",
                    help="folder that gets the run's work folder (default: <system temp>/motion-script)")
    ap.add_argument("--fps", type=float, default=6.0, help="frames per second to keep (default 6)")
    ap.add_argument("--run-frames", type=int, default=12, help="frames per describer run (default 12)")
    ap.add_argument("--jobs", type=int, default=4, help="describers at a time (default 4)")
    ap.add_argument("--save", action="store_true", help="also save the run as an example (save.py)")
    save.add_options(ap)
    ap.add_argument("--timeout", type=int, default=1800, help="seconds for the runner's whole run (default 1800)")
    args = ap.parse_args()
    missing = [t for t in TOOLS if not shutil.which(t)]
    if missing:
        sys.exit(f"not found on PATH: {', '.join(missing)}")
    out_root = describe.rule_safe(args.out_root.expanduser().resolve())
    source = None
    if args.video.startswith(("http://", "https://")):
        video, source = download(args.video, out_root)
        video = describe.rule_safe(video.resolve())
        print(f"downloaded: {video}")
    else:
        video = describe.rule_safe(Path(args.video).expanduser().resolve())
    if not video.is_file():
        sys.exit(f"no such file: {args.video}")
    if args.fps <= 0 or args.run_frames < 2 or args.jobs < 1:
        sys.exit("--fps must be above 0, --run-frames at least 2 and --jobs at least 1")
    example, not_saved, saved_before = find_example(args, video, source) if args.save else (None, None, False)
    if saved_before:
        try:
            print(example.saved_again())
        except save.NotSaved as error:
            sys.exit(f"not saved: {error}")
        return
    work = work_folder(out_root, video)
    if source:
        (work / "source.json").write_text(json.dumps(source, indent=2) + "\n")
    run, retry, allowed = commands(video, work, args)
    cmd = ["claude", "-p", "--agent", RUNNER, "--plugin-dir", str(describe.PLUGIN_ROOT),
           "--permission-mode", "dontAsk", "--tools", "Bash,Read", "--allowedTools", *allowed, *describe.COMMON]
    own_folder(work, "the work folder", private=True)  # again, right before the runner reads its settings there
    data, err = describe.claude(cmd, prompt(video, work, run, retry), work, args.timeout, LONG_BASH)
    # Before runner.json is there: the describers and the merge only. Not after a failure, whose message comes first.
    spent = None if err else describe.usage(work)
    if data is not None:
        (work / "runner.json").write_text(json.dumps(data, indent=2) + "\n")
    if err:
        sys.exit(f"runner: {err}\nwork folder: {work}")
    answer = data["result"].strip()
    if any(line.startswith(FAILED) for line in answer.splitlines()):
        print(answer)
    elif (work / "script.md").is_file():
        print(report(video, work, spent))
    else:
        sys.exit(f"runner: it ended with no script.md and no {FAILED} line; it answered: {answer}\nwork folder: {work}")
    total = describe.usage(work)
    models = ", ".join(data.get("modelUsage") or {}) or "no model"
    print(f"\nRunner ({models}): ${data.get('total_cost_usd') or 0:.4f}; "
          f"total with the runner: ${total['total_cost_usd']:.4f}", flush=True)
    if example:
        try:
            print(f"\n{example.save(work)}")
        except save.NotSaved as error:
            not_saved = error
    if not_saved:
        sys.exit(f"\nnot saved: {not_saved}\nwork folder: {work}")


if __name__ == "__main__":
    main()

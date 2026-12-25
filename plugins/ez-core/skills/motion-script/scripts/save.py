#!/usr/bin/env python3
"""Save a finished motion-script run as an example: a document with the script and the video beside it.

    save.py <work folder of the run> [--link <url>] [--examples-command <command>] [--examples-step]

run.py --save saves through Example itself, right after the run. The work folder's script.md, summary.md and
manifest.json give the script, the summary and the video; source.json, which run.py writes for a video it downloaded,
gives the link, the site, the video's id, its author and its caption. --link names the link of a run that has no
source.json (a run made from a file); yt-dlp then reads those facts without downloading.

Where examples are kept is the user's own: the command in the setting motion_examples_command, or --examples-command.
It holds the word {action}, which this script replaces with one of these, adding the arguments shown after the command:

    file list                                 the saved files, one a line: <path> | <n> bytes | ...
    doc get     <path> --out <file>           exit 0 when the document exists
    doc put     <path> --file <file> --new    saves a document that is not there yet; prints `page: <link>`
    file upload <file> --to <path>            saves a file
    show                                      prints `page: <link>` of the place the examples are kept in

With the setting motion_examples_step on, or --examples-step, each example also gets a step with one done condition,
ticked once the document is read back and the video is in the file list. The command then also takes:

    show --json                               {"steps": [{id, goal, status}], "doneConditions": [{position, text,
                                              step, checked}]}
    step add    <id> --title <t> --goal <g> --source <s>
    done add    --step <id> --condition <text>
    done tick   <position>
    step set    <id> --status <STEP_STATUS> --no-code-change --no-rows --done <note>

An example whose name a done condition or a step's goal holds has its step already.

The document is examples/<site>-<id>.md and the video assets/<site>-<id>.<ext>, so one video has one example. The
document is saved first and the video last: a video that is there means the example is complete, and a run that finds
only the document adds the video.

Standard library only; run with `python3 -I`.
"""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
SETTINGS = CONFIG_HOME / "ez-skills" / "settings.json"
SETTING = "motion_examples_command"
STEP_SETTING = "motion_examples_step"
STEP_STATUS = "implemented — pending your test"  # a saved example's step, for the user to close
COMMAND_TIMEOUT = 900  # seconds for one call of the examples command; an upload can be long
FACTS_TIMEOUT = 120  # seconds for yt-dlp to read a link's facts
YTDLP = ("yt-dlp", "--no-playlist", "--no-config")  # one video, no settings of the user's
FACTS = "%(.{id,extractor,uploader,channel,description})j"  # yt-dlp's output template for source_of()
SHARE_PARAMS = {"igsh", "igshid", "fbclid", "mibextid", "si", "feature"}  # who shared the link, not which video
# A parameter that gives access to the video rather than naming it: a password, a token, a signed link's signature, key
# or expiry. The short words count only as a whole word of the name (auth_key, authKey), so author and design stay.
SECRET_PARAM = re.compile(
    r"^x-(?:amz|goog)-|token|signature|passw|secret|credential|(?:api|auth|access|private)key"
    r"|(?<![a-z])(?:sig|key|auth|authorization|expires?|expiry|exp|policy|hmac|jwt|pass|passcode|pwd|username"
    r"|session|sessionid|hdnea|hdnts|hdntl)(?![a-z])", re.IGNORECASE)
TITLE_MAX = 90
STEP_TITLE_MAX = 60
CAPTION_MAX = 500


class NotSaved(Exception):
    """Why the example was not saved, in words for the user."""


def setting(name):
    """A setting's value in the settings file, None when it has none."""
    try:
        return json.loads(SETTINGS.read_text()).get("ez-core", {}).get(name)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, AttributeError) as error:
        raise NotSaved(f"cannot read {SETTINGS}: {error}") from None


def examples_command(given=None):
    """The examples command: the one given, else the setting's; None when there is none."""
    if given:
        return given
    value = setting(SETTING)
    if value and not isinstance(value, str):
        raise NotSaved(f"{SETTING} in {SETTINGS} is not a string")
    return value or None


def required_command(given=None):
    """examples_command(), or NotSaved when there is none."""
    command = examples_command(given)
    if not command:
        raise NotSaved(f"the setting {SETTING} is not set")
    return command


def wants_step(given=False):
    """Whether a save also adds a step: when asked for, else when the setting says so."""
    return given or setting(STEP_SETTING) in (True, "true")


def add_options(parser):
    """The options that run.py and this script share."""
    parser.add_argument("--examples-command", help=f"the examples command (default: the setting {SETTING})")
    parser.add_argument("--examples-step", action="store_true",
                        help=f"also add a step for the example (default: the setting {STEP_SETTING})")


def reason_of(text):
    """The end of a program's error output, on one line."""
    return " ".join(text.split())[-500:]


def call(command, action, *more):
    """Run the examples command for one action, with no shell, and return the finished process."""
    try:
        words = shlex.split(command)
    except ValueError as error:
        raise NotSaved(f"{SETTING} is not a command: {error}") from None
    if "{action}" not in words:
        raise NotSaved(f"{SETTING} does not hold the word {{action}}")
    at = words.index("{action}")
    try:
        return subprocess.run([*words[:at], *action.split(), *words[at + 1:], *map(str, more)], capture_output=True,
                              text=True, errors="replace", check=False, timeout=COMMAND_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise NotSaved(f"{action}: {error}") from None


def must(command, action, *more):
    p = call(command, action, *more)
    if p.returncode != 0:
        raise NotSaved(f"{action}: {reason_of(p.stderr or p.stdout) or f'exit {p.returncode}'}")
    return p.stdout


def page_of(output):
    return next((line[len("page: "):].strip() for line in output.splitlines() if line.startswith("page: ")), None)


def source_of(facts, url):
    """What source.json holds, from the facts yt-dlp printed with FACTS."""
    return {"link": clean_link(url), "site": facts.get("extractor") or "video", "id": facts.get("id"),
            "uploader": facts.get("uploader"), "channel": facts.get("channel"), "caption": facts.get("description")}


def read_source(url):
    """A link's source, read by yt-dlp without downloading the video."""
    cmd = [*YTDLP, "--skip-download", "--print", FACTS, "--", url]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", check=False, timeout=FACTS_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise NotSaved(f"yt-dlp: {error}") from None
    try:
        if p.returncode != 0:
            raise ValueError
        return source_of(json.loads(p.stdout.strip().splitlines()[-1]), url)
    except (IndexError, ValueError):
        raise NotSaved(f"yt-dlp {url}: {reason_of(p.stderr) or f'exit {p.returncode}'}") from None


def is_secret(param):
    """Whether a parameter's name says that it gives access to the video."""
    return SECRET_PARAM.search(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", param)) is not None


def clean_value(value):
    """A parameter's value, cleaned when it is a link; empty when it is a link that cannot be read."""
    if not value.lower().startswith(("http://", "https://")):
        return value
    try:
        return clean_link(value)
    except ValueError:
        return ""


def clean_link(url):
    """The link without its user name, password, access and tracking parameters, also in a link that one of its
    parameters holds. What names the video stays."""
    parts = urlsplit(url)
    query = [(k, clean_value(v))
             for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k not in SHARE_PARAMS and not k.startswith("utm_") and not is_secret(k)]
    return urlunsplit(parts._replace(netloc=parts.netloc.rpartition("@")[2], query=urlencode(query), fragment=""))


def example_name(source, video):
    """<site>-<id> for a video from a link, the file's name for any other. A file in a downloads folder is one run.py
    named <Site>-<id>, so its site is lowercased like a link's and both get the same name."""
    if source and source.get("id"):
        name = f"{source['site'].lower()}-{source['id']}"
    elif video.parent.name == "downloads":
        site, dash, rest = video.stem.partition("-")
        name = f"{site.lower()}{dash}{rest}"
    else:
        name = video.stem
    # A name with no Latin letter or digit leaves nothing, so the size tells such files apart.
    return re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-") or f"video-{video.stat().st_size}"


def one_line(text, limit):
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def plain(text):
    """Text from the site, with the characters Markdown reads as formatting, links or HTML escaped."""
    return re.sub(r"([\\`*_{}\[\]<>#|~!])", r"\\\1", text)


def title_of(summary, name):
    """The summary's first sentence, cut to a title."""
    first = re.split(r"(?<=[.!?])\s", " ".join(summary.split()).lstrip("-* "), maxsplit=1)[0]
    return one_line(first, TITLE_MAX).rstrip(".") or name


def outputs(work):
    """A finished run's script and summary, as describe.py wrote them; "" for a missing summary.md."""
    summary_file = work / "summary.md"
    summary = summary_file.read_text().strip() if summary_file.is_file() else ""
    return (work / "script.md").read_text().strip(), summary


def document(work, name, video_path, source):
    """The example's Markdown."""
    script, summary = outputs(work)
    fps = json.loads((work / "manifest.json").read_text()).get("fps")
    made = datetime.fromtimestamp((work / "script.md").stat().st_mtime)
    facts = [f"Link: {source['link']}"] if source else []
    facts += [f"Video: [{Path(video_path).name}]({video_path})",
              f"Motion script made {made:%Y-%m-%d} with the `motion-script` skill"
              + (f" ({fps:g} fps)." if fps else ".")]
    parts = [f"# Example: {plain(title_of(summary, name))}", " · ".join(facts)]
    if source:
        author, channel = (one_line(source.get(key), TITLE_MAX) for key in ("uploader", "channel"))
        by = author or channel or "an author the site does not name"
        if author and channel and channel != author:
            by += f" ({channel})"
        caption = one_line(source.get("caption"), CAPTION_MAX)
        parts.append(f"By {plain(by)}" + (f", caption \"{plain(caption)}\"." if caption else ", no caption."))
    fence = "`" * max(3, 1 + max((len(run) for run in re.findall(r"`+", script)), default=0))
    parts += [f"## Summary\n\n{plain(summary) or 'None.'}", f"## Motion script\n\n{fence}text\n{script}\n{fence}"]
    return "\n\n".join(parts) + "\n"


class Example:
    """One video's place among the saved examples."""

    def __init__(self, command, video, source, step=False):
        self.command, self.video, self.source, self.step = command, video, source, step
        self.name = example_name(source, video)
        self.doc = f"examples/{self.name}.md"
        self.asset = f"assets/{self.name}{video.suffix.lower()}"

    def is_saved(self):
        """Whether the video is there already, which is saved last. A file has only its name to know it by, so another
        file of the same name but not the same size is not taken for it."""
        for line in must(self.command, "file list").splitlines():
            path, _, rest = line.partition(" | ")
            path = path.strip()
            if os.path.splitext(path)[0] != f"assets/{self.name}":
                continue
            size = re.match(r"(\d+) bytes", rest)
            if not self.source and size and int(size[1]) != self.video.stat().st_size:
                raise NotSaved(f"another video is saved as {path}; rename the file and save again")
            return True
        return False

    def place(self):
        """The link of the place the examples are kept in, else the document's path. A failed `show` only loses the
        link, never turns a saved example into a failed one."""
        try:
            return page_of(must(self.command, "show")) or self.doc
        except NotSaved:
            return self.doc

    def saved_again(self):
        """The line for an example that was saved before, after adding its step when it has none."""
        return f"already saved: {self.name}, {self.place()}{self.with_step()}"

    def with_step(self):
        """Add the step when one is wanted, and return what the reply says about it."""
        if not self.step:
            return ""
        try:
            added = self.add_step()
        except (NotSaved, OSError, ValueError, KeyError, TypeError) as error:
            raise NotSaved(f"the example {self.name} is saved, its step is not; save again to add it. {error}") from None
        return f" (step {added} added)" if added else ""

    def state(self):
        out = must(self.command, "show", "--json")
        try:
            state = json.loads(out)
            return state["steps"], state["doneConditions"]
        except (ValueError, KeyError, TypeError):
            raise NotSaved("show --json: not the steps and done conditions") from None

    def names_it(self, text):
        return re.search(rf"\b(?:examples|assets)/{re.escape(self.name)}\.", text or "") is not None

    def add_step(self):
        """Add the example's step with its one done condition, or finish one that an earlier save left half made.
        Return its id, or None when the example has its step already."""
        steps, conditions = self.state()
        condition = next((c for c in conditions if self.names_it(c.get("text"))), None)
        step = next((s for s in steps if (condition and s["id"] == condition.get("step"))
                     or self.names_it(s.get("goal"))), None)
        if step and step["status"] != "not started":
            return None
        title = self.saved_title()
        if step:
            number = step["id"]
        else:
            number = f"{max((int(s['id']) for s in steps), default=0) + 1:02d}"
            count = 1 + sum("examples/" in (c.get("text") or "") for c in conditions)
            must(self.command, "step add", number, "--title", f"Save as example {count}: {title}", "--goal",
                 f"Keep the motion script, summary and video of this example in {self.doc}.", "--source",
                 f"Saved with `motion-script save`, {datetime.now():%Y-%m-%d}."
                 + (f" {self.source['link']}" if self.source else ""))
        if not condition:
            must(self.command, "done add", "--step", number, "--condition",
                 f"The document {self.doc} holds the {'link, the ' if self.source else ''}summary and the full motion "
                 f"script, and the video is {self.asset}.")
            condition = next((c for c in self.state()[1] if self.names_it(c.get("text"))), None)
            if not condition:
                raise NotSaved("done add: the condition is not there")
        if not condition.get("checked"):
            must(self.command, "done tick", condition["position"])
        must(self.command, "step set", number, "--status", STEP_STATUS, "--no-code-change", "--no-rows", "--done",
             f"{self.doc} and {self.asset} are saved; the document was read back and the video is in the file list.")
        return number

    def saved_title(self):
        """The title of the saved document, read back; the video has to be in the file list too."""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "saved.md"
            must(self.command, "doc get", self.doc, "--out", file)
            first = file.read_text().partition("\n")[0]
        if not self.is_saved():
            raise NotSaved(f"{self.asset} is not in the file list")
        return one_line(re.sub(r"\\(.)", r"\1", first.removeprefix("# Example: ")), STEP_TITLE_MAX)

    def save(self, work):
        """Save what is missing and return the line that says so."""
        for name in ("script.md", "manifest.json"):
            if not (work / name).is_file():
                raise NotSaved(f"no {name} in {work}")
        if self.is_saved():
            return self.saved_again()
        page = None
        with tempfile.TemporaryDirectory() as tmp:
            if call(self.command, "doc get", self.doc, "--out", Path(tmp) / "saved.md").returncode != 0:
                file = Path(tmp) / "example.md"
                try:
                    file.write_text(document(work, self.name, self.asset, self.source))
                except (OSError, ValueError) as error:
                    raise NotSaved(f"cannot write the document: {error}") from None
                page = page_of(must(self.command, "doc put", self.doc, "--file", file, "--new"))
        try:
            must(self.command, "file upload", self.video, "--to", self.asset)
        except NotSaved as error:
            raise NotSaved(f"the document {self.doc} is saved, its video is not; save again to add it. {error}"
                           ) from None
        return f"saved: {page or self.place()}{self.with_step()}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("work", type=Path, help="the run's work folder, which holds script.md")
    ap.add_argument("--link", help="the video's link, for a run made from a file")
    add_options(ap)
    args = ap.parse_args()
    work = args.work.expanduser().resolve()
    if args.link and not args.link.startswith(("http://", "https://")):
        sys.exit(f"not saved: --link is not an http(s) URL: {args.link}")
    try:
        command = required_command(args.examples_command)
        if not (work / "manifest.json").is_file():
            raise NotSaved(f"no manifest.json in {work}")
        video = Path(json.loads((work / "manifest.json").read_text())["video"])
        if not video.is_file():
            raise NotSaved(f"the video is gone: {video}")
        if args.link:
            source = read_source(args.link)
        else:
            source = json.loads((work / "source.json").read_text()) if (work / "source.json").is_file() else None
            if source:  # written by a run of an earlier version, it can hold the link as it was given
                source["link"] = clean_link(source["link"])
        print(Example(command, video, source, wants_step(args.examples_step)).save(work))
    except (NotSaved, OSError, ValueError, KeyError) as error:
        sys.exit(f"not saved: {error}")


if __name__ == "__main__":
    main()

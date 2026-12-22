"""Logs one finished subagent run of this plugin: its time, tokens and cost.

Claude Code's SubagentStop hook (hooks.json, matcher on the agent type) gives the run's JSON on stdin: `agent_type`
(`ez-core:code-checker`), `agent_id`, `agent_transcript_path`, `session_id` and `cwd`. The run's own transcript gives
the rest: its first and last time, the model and each model call's tokens.

One JSON line per run is appended to ~/.cache/ez-skills/<agent>/runs.ndjson ($XDG_CACHE_HOME when set): `time` (when the run ended), `agent`, `agent_id`, `session_id`, `cwd`, `model`,
`effort` (the agent file's), `seconds` (first to last transcript time), `turns` (model calls), `tool_calls`, `usage`
(input, cache write, cache read and output tokens, each call counted once), `cost_usd` (the tokens at the list prices
below; null for a model not listed) and `answer_chars`.

The hook can fire before the transcript holds the run's last model call, so the hook only starts a detached copy of
this script (`--wait`) and returns: that copy waits until the transcript ends with the run's answer (an assistant
message with text and no tool call, or the handback tool that some apps use to deliver it) and has not grown for QUIET
seconds, at most WAIT_MAX, then writes the line; a line written at WAIT_MAX has `"partial": true`.

Never blocks and never fails the run: any error is printed to stderr and the script exits 0.
Standard library only; run with `python3 -I`.

`python3 -I agent_run_log.py --transcript <subagent .jsonl> [--agent <type>]` logs a past run by hand.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# USD per million tokens: input, cache write, cache read, output.
PRICES = {"claude-sonnet-5-6": (2.0, 4.0, 0.10, 10.0), "claude-sonnet-5-5": (2.0, 4.0, 0.10, 10.0)}
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "ez-skills"
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
QUIET, WAIT_MAX, POLL = 5, 1800, 3  # seconds
HANDBACK = "SubagentHandback"


def when(stamp):
    """A transcript time as a datetime, or None."""
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def summary(transcript):
    """Times, model, tokens and tool calls of one subagent transcript."""
    times, seen, tools = [], set(), 0
    usage = dict.fromkeys(USAGE_KEYS, 0)
    model, answer = None, ""
    with open(transcript, encoding="utf-8") as lines:
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            stamp = when(event.get("timestamp"))
            if stamp:
                times.append(stamp)
            message = event.get("message") or {}
            if event.get("type") != "assistant":
                continue
            model = message.get("model") or model
            if message.get("id") not in seen:  # one model call is written as several lines with the same usage
                seen.add(message.get("id"))
                for key in USAGE_KEYS:
                    usage[key] += (message.get("usage") or {}).get(key) or 0
            for part in message.get("content") or []:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "tool_use":
                    tools += 1
                    answer = (part.get("input") or {}).get("message") or answer  # a handback tool carries the answer
                elif part.get("type") == "text" and part.get("text"):
                    answer = part["text"]
    seconds = round((max(times) - min(times)).total_seconds(), 1) if len(times) > 1 else None
    return {"model": model, "seconds": seconds, "turns": len(seen), "tool_calls": tools, "usage": usage,
            "answer_chars": len(answer)}


def cost(model, usage):
    """The run's cost at list prices, or None for a model with no listed price."""
    rates = PRICES.get(model or "")
    if not rates:
        return None
    return round(sum(usage[key] * rate for key, rate in zip(USAGE_KEYS, rates)) / 1e6, 6)


def effort(agent):
    """The `effort:` of this plugin's agent file for `plugin:name`, or None."""
    path = PLUGIN_ROOT / "agents" / f"{agent.split(':')[-1]}.md"
    try:
        head = path.read_text(encoding="utf-8").split("---")[1]
    except (OSError, IndexError):
        return None
    return next((line.split(":", 1)[1].strip() for line in head.splitlines() if line.startswith("effort:")), None)


def record(hook):
    """The run's log line from the hook's input."""
    agent = hook.get("agent_type") or "unknown"
    run = summary(hook["agent_transcript_path"])
    return {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "agent": agent,
            "agent_id": hook.get("agent_id"), "session_id": hook.get("session_id"), "cwd": hook.get("cwd"),
            "model": run["model"], "effort": effort(agent), "seconds": run["seconds"], "turns": run["turns"],
            "tool_calls": run["tool_calls"], "usage": run["usage"], "cost_usd": cost(run["model"], run["usage"]),
            "answer_chars": run["answer_chars"]}


def answered(transcript):
    """True when the transcript's last assistant line is the run's answer: text and no tool call, or the handback."""
    last = None
    with open(transcript, encoding="utf-8") as lines:
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "assistant":
                last = [part for part in (event.get("message") or {}).get("content") or [] if isinstance(part, dict)]
    if not last:
        return False
    tools = [part.get("name") for part in last if part.get("type") == "tool_use"]
    return tools == [HANDBACK] or (not tools and any(part.get("type") == "text" for part in last))


def settled(transcript):
    """Waits for the answer and QUIET seconds with no change; False when WAIT_MAX passed first."""
    start = time.time()
    while time.time() - start < WAIT_MAX:
        if time.time() - os.path.getmtime(transcript) >= QUIET and answered(transcript):
            return True
        time.sleep(POLL)
    return False


def detach(hook):
    """Starts the waiting copy of this script in its own session, so the hook returns at once."""
    subprocess.Popen([sys.executable, "-I", str(Path(__file__).resolve()), "--wait", json.dumps(hook)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def append(line):
    """Appends the line to the agent's run log."""
    log = CACHE / line["agent"].split(":")[-1] / "runs.ndjson"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps(line) + "\n")
    return log


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--transcript", help="log a past run from its subagent transcript instead of the hook's stdin")
    ap.add_argument("--agent", default="ez-core:code-checker", help="the agent type for --transcript")
    ap.add_argument("--wait", metavar="HOOK_JSON", help=argparse.SUPPRESS)  # the detached copy the hook starts
    args = ap.parse_args()
    try:
        if args.transcript:
            hook = {"agent_type": args.agent, "agent_transcript_path": args.transcript,
                    "agent_id": Path(args.transcript).stem.removeprefix("agent-")}
        elif args.wait:
            hook = json.loads(args.wait)
        else:
            detach(json.load(sys.stdin))
            return 0
        whole = True if args.transcript else settled(hook["agent_transcript_path"])
        line = record(hook)
        if not whole:
            line["partial"] = True
        log = append(line)
        if args.transcript:
            print(f"{log}: {json.dumps(line)}")
    except Exception as error:  # a log failure must never stop the session
        print(f"agent_run_log: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

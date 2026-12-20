---
name: motion-script
description: >-
  Turns a video into a timed motion script: one line per motion with its start
  and end time, the element and what it does ("0:00.0-0:04.0  background image
  slowly zooming in", "0:00.5-0:01.5  text "Sale" sliding in from the left").
  ffmpeg extracts the frames, OpenCV measures zoom, pan, fades and moving
  regions, a Haiku frame-describer agent names what moves in each short run of
  frames, and one Sonnet pass merges the runs. Use when the user asks to turn a
  video or animation into a script, to describe or list its animations or
  motions frame by frame, says motion-script, or invokes /motion-script. Not
  for transcribing speech or summarizing a video's story.
---

# motion-script

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

Writes the motion script of one video. The session that asks starts one command and passes on its answer: `run.py` starts the `motion-script-runner` agent through `claude -p` without this session's CLAUDE.md files, rules, memory, hooks or settings, and the runner runs the scripts, reads the script they write and answers. Claude Code, Codex and Cursor run the same command.

## Settings

- Scripts: `${CLAUDE_PLUGIN_ROOT}/skills/motion-script/scripts/`
  - `run.py`: the tools check, the work folder, the runner, the runner's cost;
  - `extract_frames.py`: frames at a set rate, each frame's time, scene cuts;
  - `motion.py`: OpenCV motion between consecutive frames, as numbers and events;
  - `describe.py`: one brief per run of frames, the `frame-describer` agent on each run (Haiku 5.5), the merge (Sonnet 5.5), the usage.
- Agents: `${CLAUDE_PLUGIN_ROOT}/agents/motion-script-runner.md` (`model: haiku`) and `${CLAUDE_PLUGIN_ROOT}/agents/frame-describer.md` (`model: haiku`). The scripts load them from this plugin's folder with `--plugin-dir`, so the agents next to the scripts run.
- Merge prompt: `${CLAUDE_PLUGIN_ROOT}/skills/motion-script/references/merge.md`.
- Needs `ffmpeg` and `ffprobe`, `uv` (it fetches OpenCV and NumPy for `motion.py` only, no global install), and the `claude` CLI signed in.

Below, `<scripts>` is the scripts folder.

## On invoke

1. **The video** — the file the user named. None named, or the file does not exist: ask for it, and stop.
2. **Run** — one command, in the foreground, with the longest timeout the agent's shell tool takes (Claude Code: 600000 ms): it takes one to a few minutes, and a background run costs the session two more model calls (the wait and the read of its output). Only a run that may last longer than that timeout (a video of several minutes) goes in the background:

   ```bash
   python3 -I <scripts>/run.py <video> --out-root <temp>/motion-script
   ```

   - `--out-root`: the temp folder the user's rules name, with `motion-script` under it; the rules name none → leave the option out (the system temp folder). The run's work folder is `<out-root>/<video file name without extension>-<YYYYMMDD-HHMM>`: frames, measurements, briefs and answers stay there; nothing goes in a repo.
   - `--fps <n>`: frames a second, 6 by default; only when the user asks for another rate (4 to 8 is the useful range: fewer misses fast motion, more costs more). `--run-frames <n>` (frames per describer run, default 12) and `--jobs <n>` (describers at a time, default 4) likewise.

   The session runs none of the runner's steps itself and reads none of the work folder's files: the command's output is the answer.
3. **A failure** — the command prints `not found on PATH`, `no such file`, `runner: …` or the runner's `Failed:` line: report it as it is, with the command. A describer, merge or runner error is often a sign-in or quota error of the `claude` CLI: that goes to the user. Never write the script yourself in its place, and never run the steps in the session instead.

## Reply

The command's output, as it printed it:

1. The first line: the video, how many motions the script has, and the path of `script.md`.
2. The script, in a `text` block: `<m:ss.s>-<m:ss.s>  <element> <motion>`, one line per motion, ordered by start time.
3. The cost: the runner's `Cost:` line (the total and each model's cost: `claude-haiku-5-5` for the describers, `claude-sonnet-5-5` for the merge), then `run.py`'s `Runner` line (the runner's own cost and the total with it).
4. Each frame the describers could not read, one line each.

## How it works

1. `run.py` checks the tools, makes the work folder and starts `claude -p --agent ez-core:motion-script-runner` there with three exact commands (`extract_frames.py`, `uv run -q motion.py`, `describe.py all`, items 2 to 7), the retry commands (`describe.py describe`, which describes only the runs with no answer yet, then `merge` and `usage`) and a permission for only those exact commands and for reading the work folder, which is new and only the user can open; a video or folder path with a line break, a control character or one of `*`, `?`, `[`, `]` is refused. Its runs and the ones `describe.py` starts load no CLAUDE.md files, no memory, no hooks and no user settings (so no other plugin's skills, hooks or output style). When the runner ends, it adds the runner's run (`runner.json`) to `usage.json`.
2. `extract_frames.py` keeps the first source frame at or after each step of the rate, unchanged (long edge 960 px by default), and writes `manifest.json`: each frame's time, which is the time of the source frame it holds, and ffmpeg's scene cuts.
3. `motion.py` measures each frame pair with OpenCV: the whole picture's scale, rotation and shift, its brightness, and the regions that move against it; it joins the pairs into events (`zoom_in`, `pan_left`, `fade_out`, `element_move`, `cut`) in `motion.json`. Its `pan_*` names say where the view moves; `describe.py` turns them into the way the picture moves on screen. A zoom or pan counts only when the points that follow it span at least a fifth of the frame's width and height and half of one of them and it fits clearly more points than no motion does; otherwise (a word or a bar moving on a flat background) the background is taken as still and the motion is an element's. A fade counts only when most of the picture gets darker or brighter, after the whole picture's motion is removed. A cut counts only when ffmpeg's scene detection flags the pair and the background does not track through it.
4. `describe.py briefs` splits the frames into runs of `--run-frames` frames, each starting on the last frame of the one before and none crossing a cut, and writes one brief per run: the frames' files and times, the events that overlap the run and each pair's numbers, in viewer words.
5. `describe.py describe` runs `claude -p --agent ez-core:frame-describer` on each brief, allowed to read only the work folder's `frames/`. The agent reads the frames and answers one line per motion, `<start>-<end> | <element> | <motion> | <evidence>`: the numbers decide the kind, direction and timing of a whole-picture motion, the frames decide what each element is and what the numbers cannot show.
6. `describe.py merge` gives the events and every run's lines to `claude -p --model sonnet` with `references/merge.md`, which joins a motion across runs, lets the measured events win on whole-picture motion, and writes `script.md`.
7. `describe.py usage` adds up each `claude -p` run's `modelUsage` (tokens and cost per model) into `usage.json`.

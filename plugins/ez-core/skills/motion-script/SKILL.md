---
name: motion-script
description: >-
  Turns a video into a timed motion script: one line per motion with its start
  and end time, the element and what it does ("0:00.0-0:04.0  background image
  slowly zooming in", "0:00.5-0:01.5  text "Sale" sliding in from the left").
  ffmpeg extracts the frames, OpenCV measures zoom, pan, fades and moving
  regions, a Haiku frame-describer agent names what moves in each short run of
  frames, and one Sonnet pass merges the runs and adds a short plain summary of
  the video, with its on-screen text. Takes a video file or a video URL (Facebook, Instagram, YouTube, TikTok and other sites yt-dlp reads), which it downloads itself. `motion-script save` also saves the run as an example, with its video, where the user's setting says. Use when the user asks to turn a
  video or animation into a script, to describe or list its animations or
  motions frame by frame, to save a reel or a motion script as an example, says
  motion-script, or invokes /motion-script. Not for transcribing speech.
argument-hint: "[save] <video file or URL> | save"
---

# motion-script

Arguments: `$ARGUMENTS`

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

Writes the motion script of one video. The session that asks starts one command and passes on its answer: `run.py` starts the `motion-script-runner` agent through `claude -p` without this session's CLAUDE.md files, rules, memory, hooks or settings, the runner runs the scripts and answers whether they worked, and `run.py` prints the script and the summary from the files they write. Claude Code, Codex and Cursor run the same command.

## Settings

- Scripts: `${CLAUDE_PLUGIN_ROOT}/skills/motion-script/scripts/`
  - `run.py`: the tools check, the work folder, the runner, the reply (§ Reply), the runner's cost, and with `--save` the saving;
  - `save.py`: saves a finished run as an example (§ Save);
  - `extract_frames.py`: frames at a set rate, each frame's time, scene cuts;
  - `motion.py`: OpenCV motion between consecutive frames, as numbers and events;
  - `describe.py`: one brief per run of frames, the `frame-describer` agent on each run (Haiku 5.5), the merge (Sonnet 5.6; writes `script.md` and `summary.md`), the usage.
- Agents: `${CLAUDE_PLUGIN_ROOT}/agents/motion-script-runner.md` (`model: haiku`) and `${CLAUDE_PLUGIN_ROOT}/agents/frame-describer.md` (`model: haiku`). The scripts load them from this plugin's folder with `--plugin-dir`, so the agents next to the scripts run.
- Merge prompt: `${CLAUDE_PLUGIN_ROOT}/skills/motion-script/references/merge.md`.
- Needs `ffmpeg` and `ffprobe`, `yt-dlp` (only for a URL), `uv` (it fetches OpenCV and NumPy for `motion.py` only, no global install), and the `claude` CLI signed in.

- Examples command: `${user_config.motion_examples_command}`: where `save` keeps the examples (§ Save). Not empty → pass it to `run.py --save` and `save.py` as `--examples-command '<it>'`, quoted for the shell as one word. Empty → leave the option out: the scripts look for the setting in the settings file themselves.
- Examples step: `${user_config.motion_examples_step}`: `true` → add `--examples-step` to `run.py --save` and `save.py` (§ Save item 4). Anything else → leave it out, as above.

Below, `<scripts>` is the scripts folder.

## On invoke

`save` as the first argument, or a request to save the video as an example, also saves the run (§ Save). Without it nothing is saved, and the reply does not offer it.

1. **The video** — the file or the URL the user named. A URL is passed to `run.py` as it is: `run.py` downloads the video with `yt-dlp` itself (one video, no cookies, no playlist) into `<out-root>/downloads`, with no question to the user: giving a URL asks for the download. A page that needs a sign-in fails with yt-dlp's message; report it. None named (but for `save` alone, § Save item 2), or the file does not exist: ask for it, and stop.
2. **Run** — one command, in the foreground, with the longest timeout the agent's shell tool takes (Claude Code: 600000 ms): it takes one to a few minutes, and a background run costs the session two more model calls (the wait and the read of its output). Only a run that may last longer than that timeout (a video of several minutes) goes in the background:

   ```bash
   python3 -I <scripts>/run.py <video or URL> --out-root <temp>/motion-script
   ```

   - `--out-root`: the temp folder the user's rules name, with `motion-script` under it; the rules name none → leave the option out (the system temp folder). The run's work folder is `<out-root>/<video file name without extension>-<YYYYMMDD-HHMM>`: frames, measurements, briefs and answers stay there; nothing goes in a repo. run.py refuses an out-root (a link is followed to its folder) that is not the user's own or that group or others can write to, and a work folder that is a link or not the user's own mode-700 folder when the runner starts.
   - `--fps <n>`: frames a second, 6 by default; only when the user asks for another rate (4 to 8 is the useful range: fewer misses fast motion, more costs more). `--run-frames <n>` (frames per describer run, default 12) and `--jobs <n>` (describers at a time, default 4) likewise.

   The session runs none of the runner's steps itself and reads none of the work folder's files: the command's output is the answer.
3. **A failure** — the command prints `not found on PATH`, `no such file`, `download failed: …`, `runner: …` or the runner's `Failed:` line: report it as it is, with the command. A describer, merge or runner error is often a sign-in or quota error of the `claude` CLI: that goes to the user. Never write the script yourself in its place, and never run the steps in the session instead.

## Save

1. **`save <video or URL>`** — the command of § On invoke item 2 with `--save`. `run.py` saves the run itself after it prints the answer; the runner has no part in it and no permission for it. A video that is already saved is not run again: the command prints `already saved: …` and stops.
2. **`save` alone** — the run this session made last, with no new run. The session made none → ask which video, and stop. `<work folder>` is the folder of the `script.md` the run's first line names:

   ```bash
   python3 -I <scripts>/save.py <work folder>
   ```

   A run made from a file whose link the user gives gets `--link <URL>`: the example then has the link, the author and the caption, which `yt-dlp` reads without downloading.
3. **What is saved** — one document, `examples/<site>-<video id>.md` (a title from the summary, the link, the author and caption, the summary, the whole script), and the video beside it, `assets/<site>-<video id>.<the video's extension>`. The link is saved without a user name, a password, a fragment and what follows a `;`; of its parameters only the ones that name a video (`v`, `id`, `list`, `story_fbid`, `video_id`) stay, when they hold a plain id. A video from a file is named after the file and has no link. The same video always gets the same names, so saving it again adds nothing; when only the document is there, the video is added.
4. **A step for each example** — only with the setting `motion_examples_step` on: the save also adds one step, `Save as example <n>: <title>`, with one done condition that names the document and the video. It is ticked once both are read back, and the step waits for the user to close it. An example that has its step gets no second one; an example saved without one gets it when it is saved again.
5. **Where** — the setting `motion_examples_command`: a command with the word `{action}`, which `save.py` replaces with an action and runs without a shell; the actions, their arguments and the answers it expects are at the top of `save.py`. Not set → the run is made as always and nothing is saved.
6. **Not saved** — the command prints `not saved: <reason>` and exits non-zero, after the script and summary when the run itself worked. Report the reason with them. Never save the example another way.

## Reply

The command's output, as it printed it. `run.py` writes items 1 to 5 itself from `script.md`, `summary.md` and `usage.json` in the work folder:

1. For a URL, first the line `downloaded: <path>`. Then the first line: the video, how many motions the script has, and the path of `script.md`.
2. The script, whole as `script.md` holds it, in a `text` block: `<m:ss.s>-<m:ss.s>  <element> <motion>`, one line per motion, ordered by start time.
3. The summary, whole as `summary.md` holds it, or `Summary: none` when that is empty or missing, in plain text: 3 to 5 sentences or a few short bullets on what happens in the video as a viewer would tell it, with every piece of on-screen text quoted, also text that stays on screen and never moves (the script lists only what moves, so such text is only here).
4. The cost: the `Cost:` line (the total and each model's cost: `claude-haiku-5-5` for the describers, `claude-sonnet-5-6` for the merge), then, after item 5's lines, the `Runner` line (the runner's own cost and the total with it).
5. Each frame the describers could not read, one line each: `Unread: <time> <file>`, the lines that end `script.md`.
6. With `save`, the last line: `saved: <link>`, `already saved: …` or `not saved: <reason>`, the link as a link, with `(step <n> added)` when a step was added. An `already saved` video and `save` alone have only this line, and for a URL its `downloaded:` line.

## How it works

1. `run.py` checks the tools, downloads a URL's video with `yt-dlp` (best video up to 1080 px high with its sound, `--no-playlist --no-config`, the URL after `--`), makes the work folder (with `source.json`, a URL's link, author and caption) and starts `claude -p --agent ez-core:motion-script-runner` there with three exact commands (`extract_frames.py`, `uv run -q motion.py`, `describe.py all`, items 2 to 7), the retry commands (`describe.py describe`, which describes only the runs with no answer yet, then `merge` and `usage`) and a permission for only those exact commands and for reading the work folder, which is new and only the user can open; a video or folder path with a line break, a control character or one of `*`, `?`, `[`, `]` is refused. Its runs and the ones `describe.py` starts load no CLAUDE.md files, no memory, no hooks and no user settings (so no other plugin's skills, hooks or output style). When the runner ends, it prints the reply from `script.md`, `summary.md` and `usage.json` (after a failed run, the runner's `Failed:` line and the message instead) and adds the runner's run (`runner.json`) to `usage.json`.
2. `extract_frames.py` keeps the first source frame at or after each step of the rate, unchanged (long edge 960 px by default), and writes `manifest.json`: each frame's time, which is the time of the source frame it holds, and ffmpeg's scene cuts.
3. `motion.py` measures each frame pair with OpenCV: the whole picture's scale, rotation and shift, its brightness, and the regions that move against it; it joins the pairs into events (`zoom_in`, `pan_left`, `fade_out`, `element_move`, `cut`) in `motion.json`. Its `pan_*` names say where the view moves; `describe.py` turns them into the way the picture moves on screen. A zoom or pan counts only when the points that follow it span at least a fifth of the frame's width and height and half of one of them and it fits clearly more points than no motion does; otherwise (a word or a bar moving on a flat background) the background is taken as still and the motion is an element's. A fade counts only when most of the picture gets darker or brighter, after the whole picture's motion is removed. A cut counts only when ffmpeg's scene detection flags the pair and the background does not track through it.
4. `describe.py briefs` splits the frames into runs of `--run-frames` frames, each starting on the last frame of the one before and none crossing a cut, and writes one brief per run: the frames' files and times, the events that overlap the run and each pair's numbers, in viewer words.
5. `describe.py describe` runs `claude -p --agent ez-core:frame-describer` on each brief, allowed to read only the work folder's `frames/`. The agent reads the frames and answers one line per motion, `<start>-<end> | <element> | <motion> | <evidence>`: the numbers decide the kind, direction and timing of a whole-picture motion, the frames decide what each element is and what the numbers cannot show. It also writes a `gist:` line (what happens in the run) and a `text:` line for each piece of on-screen text, static text included, for the summary.
6. `describe.py merge` gives the events and every run's lines to `claude -p --model sonnet` with `references/merge.md`, which joins a motion across runs, lets the measured events win on whole-picture motion, and writes `script.md`; the same answer carries the summary after a `=== SUMMARY ===` line, which `describe.py` splits off into `summary.md` (built from the `gist:` and `text:` lines, no extra model call).
7. `describe.py usage` adds up each `claude -p` run's `modelUsage` (tokens and cost per model) into `usage.json`.

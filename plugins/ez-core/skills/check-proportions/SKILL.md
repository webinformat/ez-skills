---
name: check-proportions
description: >-
  Checks the proportions of a generated image against real sizes and a
  reference photo: one model call measures the horizon and the pixel height of
  every person, animal and large object, the script works out each one's
  implied real height (horizon ratio at any depth, pixel ratio at the same
  depth) and compares the ratios with the reference, and a judge call gives
  pass, fail or uncertain with findings per object. Use when the user asks to
  check, validate or measure proportions or scale in a generated image ("the
  child is huge", "the house looks like a toy"), says check-proportions, or
  invokes /check-proportions <image> [--reference <photo>]. Not for hands,
  faces or text in an image.
---

# check-proportions

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

Says whether the people, animals, buildings and objects in one generated image have believable sizes relative to each other, measured, never by eye. A person who dwarfs the house behind them fails, also when they stand close to the camera.

## Settings

- Script: `${CLAUDE_PLUGIN_ROOT}/skills/check-proportions/scripts/check_proportions.py`.
- Rubric the judge gets: `${CLAUDE_PLUGIN_ROOT}/skills/check-proportions/references/rubric.md` (the rules, the real sizes with their sources, the verdicts).
- Needs `uv` (it fetches Pillow for this script only) and the `claude` CLI signed in. Each run makes two to four `claude -p` calls (one measurement per image and reference, one judgement), `opus` by default; they load no CLAUDE.md files, memory, hooks or user settings, and may read only the run's work folder.

## On invoke

1. **The image** — the file the user named. None named, or the file does not exist: ask for it, and stop. A reference photo the user named (`--reference`, or "like this photo") is passed too, one `--reference` per photo; check each exists.
2. **The brief** — when the conversation says what the image should show (who, how old, the setting, the style, a scale the brief asks for, such as an exaggerated joke), pass it in one line with `--brief`. Nothing said → leave it out.
3. **Run** — one command, in the foreground, with a timeout of 900000 ms (a run takes two to five minutes):

   ```bash
   uv run -q ${CLAUDE_PLUGIN_ROOT}/skills/check-proportions/scripts/check_proportions.py <image> [--reference <photo> ...] [--brief "<text>"] --out-root <temp>/check-proportions
   ```

   - `--out-root`: the temp folder the user's rules name, with `check-proportions` under it; the rules name none → leave the option out (the system temp folder). The run's work folder is `<out-root>/<image name>-<YYYYMMDD-HHMMSS>`: the copies, the tiles and `result.json` stay there; nothing goes in a repo. The script refuses an out-root that is not the user's own or that group or others can write to, and checks the work folder again before each `claude -p` call.
   - `--model <name>`: only when the user asks for another model.

   The session does not measure or judge the image itself, before or after: the command's output is the answer.
4. **A failure** — exit 2, a `Verdict: error` line, `no such file`, `claude not found on PATH`: report it as it is, with the command. A measurement or judge error is often a sign-in or quota error of the `claude` CLI: that goes to the user. Never give a verdict of your own in its place.

## Reply

1. The first line: the verdict (`pass`, `fail` or `uncertain`) and the image.
2. Each finding of the `Verdict` block, as printed: severity, where, what is wrong, the rule.
3. Only for `fail` or `uncertain`: the objects lines the findings rest on (implied height against the real range, the judge's status) and the reference lines marked `OFF`.
4. The `Cost` line, with the path of `result.json`.

Nothing else: the other objects and numbers stay in `result.json` until the user asks.

## How it works

1. The script copies the image and each reference into a new work folder that only the user can open, as PNG, and cuts four overlapping tiles of each at full resolution (60 % of each side), so a small figure is seen unscaled.
2. One `claude -p` call per image (structured output) gives the horizon (eye level), and for every person, animal and large object (eaves and roof ridge apart, doors, windows, fences, furniture, appliances, trees, vehicles) the y of its base and its top, whether it stands on the same level ground, and its real height range in metres.
3. The script computes:
   - the **horizon ratio** of each thing on the ground: its pixel height divided by the pixels from its base up to the horizon, which equals its real height divided by the camera height at every depth; the camera height from the people and animals (the upper median of their mid real heights divided by their ratios); each thing's implied real height;
   - the **fitted eye level**: every horizon y from two frame heights above the image down to just above the highest base on the ground, scored by how far the implied heights fall outside their ranges; the best one nearest the measured horizon is kept, so a horizon misread at the foot of distant hills does not fail a sound image, and an image that no eye level can make sound says so (`no eye level fits every object`);
   - the **same-depth ratio**: a thing whose base is within 3 % of the frame height of a person's or animal's has its implied height from the pixel ratio to them;
   - each object kind's **height relative to the people**, from the horizon ratios (the camera height cancels out), in the image and in each reference: `OFF BY MORE THAN A QUARTER`, and `HALF OR DOUBLE` when it is half or twice the reference's.

   An implied height below 0.8 × its real minimum or above 1.25 × its real maximum is `OUT OF RANGE`; a measured horizon below the base of something on the ground is marked `DOUBTFUL`.
4. The judge call gets the rubric, the brief, the image, its tiles, the references and every number; it checks the readings it relies on against the tiles, and answers a verdict, a status per object and the findings. `fail` needs a `major` finding: a judge `fail` with only minor findings is reported as `pass`.
5. Exit 0 pass, 1 fail, 3 uncertain, 2 error.

# ez-skills

Ciprian's shared agent skills. Edit them only here; agents install them from
this repository.

## Plugins

| Plugin | Skills |
| --- | --- |
| `ez-core` | `wdyr` — researched recommendations; `research` — researched findings saved as a note that says what was asked and searched; `auto-run` — work without stopping (with `/goal`); `ccf` — group changed files into commits; `check-code` — DRY, SSOT, existing patterns and logic, and best-practice audit; `check-code-full` — `check-code`, then a bug review and a security review on the same scope; `short-message` — plain-text message to send; `olcm` — two commit message variants for the current changes, or one message committed at once in a repo under its `auto_commit_dirs` folders; `refine-prompt` — handoff prompt for a fresh chat from rough notes; `continue-prompt` — handoff prompt that continues this session's work in a new session; `retro` — session retrospective: a report of what the session taught with numbered proposals, then only the picked small edits to skills, rules or memories; `fc` — Figma cache with a category index; `clarify-work` — verified artifact page to clarify issues and pending items; `cr` — read a request back and start nothing until `acr`; `sql-query` — permission-checked MSSQL, MySQL and PostgreSQL queries, direct or over SSH; `ssh-cmd` — permission-checked commands on a named server over SSH; `freshsales` — Freshsales contacts: search, details and events, delete only as a command for the user; `find-skills` — find and install agent skills with the skills CLI; `motion-script` — timed motion script of a video: ffmpeg frames, OpenCV motion numbers, Haiku describes each run of frames, Sonnet merges, all run by a runner agent started without the session's rules; `motion-script save` also saves the run and its video as an example; `check-proportions` — measured proportions of a generated image: horizon and pixel heights of people, animals and large objects, implied real heights, ratios against a reference photo, pass / fail / uncertain with findings per object; `review-text` — mistakes and AI-sounding wording of a Romanian or English text, each quoted with a fix, rewritten only when asked; hooks: commit messages only from `olcm` or `ccf`, and a time and cost log line for each `code-checker` run; agents: `code-checker` — one read-only sweep of `check-code` over a large scope, started by the skill; `frame-describer` — Haiku: one run of a video's frames as timed element and motion lines, started by `motion-script` through `claude -p`; `motion-script-runner` — Haiku: the whole `motion-script` run without the starting session's CLAUDE.md, rules, memory or hooks, answering only whether the commands worked |

## Install in Claude Code

```bash
claude plugin marketplace add webinformat/ez-skills
```

```bash
claude plugin install ez-core@ez-skills
```

Updates: turn on auto-update for `ez-skills` in `/plugin` → Marketplaces, or
run `claude plugin marketplace update ez-skills`. Plugins carry no `version`,
so every pushed commit is a new version.

## Layout

```text
.claude-plugin/marketplace.json   catalog
plugins/<plugin>/.claude-plugin/plugin.json
plugins/<plugin>/skills/<skill>/SKILL.md
plugins/<plugin>/hooks/hooks.json     Claude Code hooks (ez-core: commit rule, code-checker run log)
plugins/<plugin>/agents/<agent>.md   Claude Code subagents (ez-core: code-checker, frame-describer, motion-script-runner)
```

Skills follow the Agent Skills format (`SKILL.md` with `name` and
`description`), so Cursor and Codex can use them too.

## Use in Codex and Cursor

Claude Code fills two placeholders in skill text itself: the plugin-root
placeholder and the plugin settings. Codex and Cursor do not, so each skill
that uses them starts with a short note telling the agent to fill them in.

Settings live in one file, `~/.config/ez-skills/settings.json`
(`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set), keyed
by plugin name and then by the setting name from the plugin's `userConfig`:

```json
{"ez-core": {"research_command": "python3 /path/to/notes.py research"}}
```

A missing file or key means the setting is empty.

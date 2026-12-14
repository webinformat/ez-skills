---
name: retro
description: >-
  Session retrospective in two phases. Phase one reads the current session and
  writes a report of what it taught (corrections, mistakes, repeated
  information, what worked), each lesson with the turn it came from, then
  numbered proposals: small edits to an existing skill, a rule or a memory, or
  a new skill. It stops there and changes nothing. Phase two makes only the
  proposals the user picks, one at a time, each after a yes. Use when the user
  says retro, invokes /retro, or asks to analyze the session, report what was
  learned from it, or improve skills from it. Not for auditing a skill with
  no session behind it (use skill-creator) or for a handoff prompt (use
  continue-prompt).
argument-hint: "[focus, e.g. a skill name] | apply <numbers>"
---

# retro

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

Arguments: `$ARGUMENTS`

A session shows where a skill, a rule or a memory was missing, unclear or
ignored. This skill turns that into a report the user reads first, and makes
a change only when the user picks it. Two phases, never merged into one turn:

1. **Report** — analyze and report; propose; change nothing.
2. **Apply** — make the proposals the user picked, one at a time.

Why the limits: an agent that rewrites its own instructions in full loses
detail with every pass, while small separate edits keep it (ACE,
[arXiv 2510.04618](https://arxiv.org/abs/2510.04618)); a skill that changes
itself without review is an attack surface; and one session is weak
evidence, so a change must not overfit it (Anthropic
[skill-creator](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md):
"Generalize from the feedback").

## Settings

A setting is not set when its value is empty or the settings file has no such
key.

- Report command: `${user_config.retro_command}`. It saves the report as a
  document: run it with `put <project> <task> reports/<file> --file <file>
  --new`, and with `get <project> <task> reports/<file> --out <file>` to read
  it back; it prints the document's link on a `page: <url>` line.
  - `<project>` is the project the session works on, `<task>` its task, and
    `<file>` is `retro-YYYYMMDD-HHmm.md` (the date from `date`).
  - The user's instructions say every report belongs to a task and the
    session has none → create the task the way they say first.
  - Write the report to a temporary file outside the repo and pass that file
    to `--file`.
  - The command exits non-zero → the report is not saved: say so in one line
    with the command's error, and never save it anywhere else.
  - Not set → the report lives only in the reply.

## Phase one — Report

Arguments with no `apply` and no proposal number (`P2`) start this phase. A focus in the arguments (a
skill, a topic) limits the lessons to it.

1. **Read the session.** The whole conversation from its first message: the
   user's words, the agent's replies, tool calls, errors and hook notes. When
   the context was compacted and the agent knows the session's transcript
   file, read the parts the summary dropped from it. A subagent's work counts
   only as the report it sent back.
2. **Find the lessons.** Look for these signals:
   1. the user corrected the agent, rejected a result, or asked again for
      the same thing;
   2. the user gave information a skill, rule or memory should have held
      (a path, a preference, a step);
   3. a rule or skill step was broken or skipped, a hook flagged a reply,
      or the agent had to re-read instructions;
   4. a command failed and was retried, or a workaround was used;
   5. the agent guessed and the guess was wrong;
   6. the user confirmed an approach that worked and should be kept.

   For each lesson keep: what happened, the turn it came from (the user's
   words quoted, at most one short line), how many times it came up in this
   session, and its cause.
3. **Find the cause in the text.** Read the instruction that governs the
   lesson in full (the skill, the rule file, the memory), not its
   description. Each cause is one of:
   1. **Missing** — no instruction covers it.
   2. **Unclear** — an instruction covers it but can be read two ways; name
      the file and line.
   3. **Ignored** — the instruction is clear and the agent did not follow
      it. A second copy of the same text is not the fix: name what overrode
      it (another instruction, a hook's text, a default) or say no text
      change is proposed.
   4. **Worked** — nothing to fix; keep it only when it should become an
      instruction.
4. **Write the proposals.** One per lesson that needs a change, at most
   seven, most useful first. Each proposal:
   1. names one target: an existing skill, a rule file, a memory, or a new
      skill;
   2. is one small edit in one place, shown as the exact text to add, or the
      exact old and new text; never a rewrite of a whole file or section;
   3. names the source file to edit: the skill's source repo, never an
      installed copy (a plugin cache or marketplace folder is overwritten on
      update); a target whose source the agent cannot find is named as such;
   4. says the evidence (the turn), how many times it came up, and, for a
      lesson seen once, that it was seen once: the user's instructions may
      ask for a second occurrence before a rule changes.

   A new skill is proposed only for a workflow the session went through that
   no skill covers and that will come back; the proposal holds its name, its
   one-paragraph description and the steps the session took, not a finished
   skill.
5. **Save the report** (§ Settings): the title `# Retro — <date>`, the
   session's topic in one line, the lessons (§ Report), then the proposals
   numbered `P1`, `P2`, ….
6. **Reply** and stop. Change nothing: no edit, no commit, no memory write.

## Report

Each lesson, in the saved report:

```markdown
### L1 — <the lesson in a few words>

- **What happened:** <one or two sentences>
- **Turn:** "<the user's words>" (<when>)
- **Times in this session:** <n>
- **Cause:** <missing | unclear | ignored | worked> — <file:line or "no instruction">
```

Each proposal:

```markdown
### P1 — <what changes, in a few words> (from L1)

- **Target:** <skill | rule | memory | new skill> — <source file:line>
- **Edit:** <exact text to add, or old text → new text>
- **Evidence:** <turn>; seen <n> time(s)
```

## Reply — phase one

1. The first line: how many lessons and proposals, and the report's link
   (the `page:` line), or "not saved" when the setting is empty.
2. One line per proposal: `P<n>` — what changes, where.
3. With the setting empty, the full report follows those lines, since the
   reply is its only copy.
4. One numbered question: which proposals to make. Options: each proposal
   by number (more than one may be picked), all of them, none.

Nothing to propose → the first line says so; no question.

## Phase two — Apply

Starts when the user picks proposals (`apply 1,3`, `P2`, an option of the
phase-one question), in this session or a later one. A later session reads
the report back first (§ Settings `get`).

1. Before the first edit, read the user's instructions for editing skills,
   rules and memories: they decide where an edit is made (a worktree, a
   branch, a task step), what else a rule change needs (a history line, an
   index entry) and how it is committed. Follow them; this skill does not
   replace them.
2. Take the picked proposals one at a time, in the user's order:
   1. show the proposal again with the exact edit, and ask yes or no;
   2. on yes, make that edit only, in the source file;
   3. read the changed text back; run the check the user's instructions or
      the repo name for that kind of file (a plugin or skill validator);
   4. on no, skip it and go to the next.
3. A proposal whose target changed since the report (the old text is gone)
   is not forced: say so and ask whether to drop it or write a new one.
4. Never commit or push unless the user's instructions or words say so.

## Reply — phase two

The first line: which proposals were made and which were skipped. Then one
line per edit with its file, and one line for a check that failed. Anything
left (a commit, a skipped proposal to revisit) is a numbered question.

## Do not

- Change any file in phase one.
- Rewrite a whole skill, rule file or memory, or merge several proposals into
  one edit.
- Edit an installed copy of a skill instead of its source.
- Propose a rule from one remark without saying it was seen once.
- Copy an instruction that already exists to fix an "ignored" lesson.
- Quote secrets, tokens or personal data from the session in the report.

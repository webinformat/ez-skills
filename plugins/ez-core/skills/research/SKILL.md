---
name: research
description: >-
  Researches a question the user asked and saves a note that says what was
  asked, every query run, which pages were read in full, known only from a
  search summary or could not be opened, the sourced findings and what was not
  found, linked to the project and task. Use when the user asks to research,
  investigate, look into or find out something ("research how others did X",
  "what exists for Y") and no recommendation is wanted, or says research or
  /research. Not for choosing between options (use wdyr, which saves its notes
  in the same shape).
---

# research

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

The user must be able to read the note and know what was researched, how, and
what was not found. A result with a source list is not a note.

## Workflow

1. **Pin the question.** Keep it in the user's own words, quoted as asked, with
   the scope in one or two lines (what is in, what is out). A request that can
   be read more than one way: ask one short question naming the readings before
   any search.
2. **Search and read.** While researching, keep two lists:
   1. every query run, written exactly as sent, in order;
   2. every page the findings use, marked **read in full** (opened and read),
      **summary only** (known only from a search result's summary) or **could
      not open** (with the error, such as HTTP 403, and what the summary said).

   A claim rests on a page read in full. A claim from a summary is marked
   `summary only` wherever it is used, never stated as read. A number that is
   the author's own estimate, a vendor's projection or a one-case result says
   so.
3. **Save** the note (§ Note) named `YYYYMMDD-HHmm-<slug>.md`, where it goes in
   this order:
   1. the plugin setting `research_command`:
      `${user_config.research_command}` — not set when that value is empty or
      the settings file has no such key. Write the note to a temporary file
      outside the repo, then run the command with `put <name> --new --file
      <temporary file>` added after it. When `put --help` lists `--project`
      and `--task`, add both: the project and the task this research belongs
      to (the task the session works on; when there is none, create one
      first, the way the user's instructions say). A note is never saved
      without them where the command asks for them.
      The command exits non-zero → the note is not saved: say so in one line
      with the command's error, and never save it anywhere else;
   2. when the setting is not set, the research folder the user's instructions
      name: the note is a file there;
   3. when neither is set, save nothing and leave **Saved** out of the reply.
4. **Reply** in the format below, then stop.

## Note

The note is markdown and starts with the question, so a reader sees what was
asked before any result:

```text
# <the question, short>

**Question (<who>, <date>):** <the user's words, quoted>
**Timestamp:** <YYYY-MM-DD HH:mm, zone>

## What was asked and what was researched

1. Asked: <the scope: what was in, what was out>.
2. Searched on <date> (<tool>, <N> queries): <every query, exactly as sent,
   in order; a second pass listed apart from the first>.
3. Opened and read in full: <the pages, each as a link>.
4. Known only from a search summary (not opened): <the pages; each is marked
   `summary only` where used below>.
5. Could not open: <page, the error, what its summary said>.

## Findings

<grouped as the question needs, for example Cases and Recipes; numbered>

1. <finding, with the page it comes from as a link and `summary only` when the
   page was not read in full>

## What it means

<what the findings change for the question or the project; reasoning from
the numbers spelled out>

## Not found, not checked

1. <what the question asked that no source answered; searches that returned
   nothing useful; pages that could not be opened>
```

Rules for the note:

1. Every finding has its source next to it: a link, the date of the page, and
   whether it was read in full.
2. A query that found nothing useful is still listed, with what it returned.
3. What the question asked and the note does not answer is listed under
   **Not found, not checked**, never left out.
4. Work done later on the same question (a second pass, a rewrite) is added to
   the same note with its own queries; earlier text is not removed.

## Reply format

Short: readable in a few seconds.

1. The result in one sentence.
2. Anything critical for the user's next step: a question the research could
   not answer, a page that could not be opened that matters.
3. **Saved** — the note as a link, when one was saved: the URL the command
   prints (a `page: <url>` line), else the file in the folder.

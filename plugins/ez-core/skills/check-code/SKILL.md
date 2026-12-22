---
name: check-code
description: >-
  Audits changed or named code for DRY (duplicates and near-copies, including
  originals outside the diff), single source of truth, whether the change
  follows the existing code that does the same job (how it is built and the
  rules it enforces), the language's and framework's best practices, and
  common best practices, against the project's own coding guides first.
  Fixes obvious findings, then asks fix or skip per finding
  (`auto-fix=false` asks about every one). Use when the user
  says check-code or check code, asks for a code audit, asks whether new code
  duplicates something that already exists or follows the existing patterns
  and logic, wants code checked for DRY, SSOT or best practices, or invokes
  /check-code. Not for bug hunting (/code-review) or lint.
argument-hint: "[paths | base-branch] [auto-fix=false]"
---

# check-code

**Placeholders.** Where a path or value below still shows a `${…}` placeholder instead of a real value, fill it in yourself: the plugin-root placeholder (named `CLAUDE_PLUGIN_ROOT`) is this plugin's folder, two levels above the folder that holds this file; a settings placeholder (named `user_config.<name>`) is the value of `<name>` under `"ez-core"` in `~/.config/ez-skills/settings.json` (`$XDG_CONFIG_HOME/ez-skills/settings.json` when that variable is set). A missing file or key means the setting is empty.

Arguments: `$ARGUMENTS`

Five checks over a scope: **DRY**, **SSOT**, **pattern and logic**,
**language best practices** and **common best practices**. Bugs are
`/code-review`'s job and style errors the linter's: passing lint or a clean
`/code-review` is never a clean check-code. A rule the existing code applies
and the change skips is check-code's (§ 3 Pattern and logic): `/code-review`
looks for correctness bugs, not for what the code doing the same job does.

## Settings

A plugin setting is not set when its value is empty or the settings file has
no such key.

- Audit command: `${user_config.audit_command}` (saves each audit as a
  document; when set, it wins over the audit folder)
- Audit folder: `${user_config.audit_dir}`
- In both, `<project>` stands for the main repo's folder name: the parent of
  `git rev-parse --git-common-dir`, so a worktree maps to its main repo.

## Arguments

- Paths or folders → they are the scope.
- A branch name (`git rev-parse --verify <name>` succeeds) → the base; the
  scope is `git diff <base>...HEAD`.
- `auto-fix=false` (also `auto-fix: false`, `--auto-fix=false`) → ask about
  every finding. Any other wording or none → auto-fix is on.

## 1. Scope

1. Paths from the arguments or the message.
2. Else the changes: `git diff --name-only`, `git diff --cached --name-only`
   and `git ls-files --others --exclude-standard` (or `<base>...HEAD` when a
   base is given).
3. Nothing found → ask what to check (paths, folder, branch) and stop. Never
   audit the whole repo unless asked.

Leave out lockfiles, generated output, vendored code and binaries.

**Scope expansion (required).** Add every candidate the DRY and SSOT sweeps
turn up, including unchanged files outside the diff, and the analogues the
pattern and logic check finds for each change. The original of a copy is
by definition an unchanged file: audit only the diff and the copy is
invisible. Candidates are read to
judge the scope, not audited for their own faults.

**List chain (required).** For every list the scope adds or changes, in the
UI (a `v-for`, a `.map()` in JSX, a Blade `@foreach`, a table) or on the
server (an endpoint, service or query that returns rows), follow the chain
both ways through unchanged files: from the UI list to the composable,
store or API client, the route, the service and the query; from a list
endpoint to the screens that call it. Every link is audited against
[general.md § Bounded lists](guides/general.md#bounded-lists), whatever
the stack: an unbounded link outside the diff is a finding of the scope,
because the changed list depends on it.

## 2. Rules to check against

Read each in full this turn; a `grep` hit is evidence, not reading.

1. **The repo's own rules:** `CLAUDE.md`, `AGENTS.md`, and the coding docs in
   the repo (`ls docs/`; UI guides such as `docs/ui/*` when the scope touches
   visuals).
2. **Shared guides:** `ls` the [guides](guides/) folder next to this file
   (`${CLAUDE_PLUGIN_ROOT}/skills/check-code/guides`). Read the
   general guide and every guide whose language, framework or topic the scope
   touches (the file names say which). The listing is the inventory, not
   memory.
3. **Official sources:** detect the stack from manifests (`package.json`,
   `composer.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, …) and file
   extensions. For a language or framework no guide above covers, use its
   source in [references/languages.md](references/languages.md).

Precedence: repo rules > shared guides > official sources > general
knowledge. Every finding cites the rule it breaks; a preference with no
source is at most `nit`.

## 3. The five checks

### DRY — duplication sweep

Runs backwards: for every added file or added exported symbol, hunt the
original that already existed. Run from the repo root and record each command
with what it returned (this is the sweep evidence).

1. **What is new:** `git diff --name-status` matching the scope; `A` rows and
   new exported symbols in `M` rows are the targets.
2. **Role search** on the role noun (what the thing is, never the page,
   feature or campaign name): `rg -il "<role>"` across the shared code folders
   (components, composables, hooks, utils, lib, helpers, services, stores).
3. **Symbol and literal search:** exported names, endpoint paths, i18n keys,
   table names, regexes, distinctive strings and magic numbers the new code
   carries.
4. **Structure search:** `fd -t d "<Role>"`: does a folder for this role
   exist?

Open the top three candidates per target and compare the real surface:
signature, props, emits, slots, template, behavior. A different name is not a
different thing; two functions doing the same transform are duplicates. Also
flag repeated blocks, copy-pasted branches and the same condition in several
places inside the scope.

A near-copy (a renamed prop, a dropped slot, a trimmed body) is `major`, and
`critical` when the copies already disagree. Never downgrade it because it is
"only similar".

### SSOT — one owner per fact

For every piece of data, config, constant, type, business rule, endpoint,
translation or design token the scope adds or changes, find its owner. Flag:

- a second owner: the same constant, config, rule or type defined again
  instead of imported (search by value and by name);
- an endpoint or query called outside the layer that owns it (API client,
  service, repository) when that layer exists;
- derived state stored and kept in sync instead of computed from its source;
- the same value in several config or env files, or hardcoded where config
  owns it;
- a type copied field by field from a shared type or schema instead of
  derived from it (`Pick`, `z.infer`, generated types);
- docs or comments that restate a value the code owns.

Owners that already disagree → `critical`; otherwise `major`.

### Pattern and logic — follow the existing code

For every function, endpoint, handler, query, job, component or form the
scope adds or changes, find the existing code that does the same job (its
analogues), then check that the change is built the same way and enforces
the same rules. Record each search with what it returned, as for DRY.

1. **Find the analogues**, from the repo root:
   - same data: other code that reads or writes the same model, table,
     store or API resource (`rg` on its name and on the endpoint path);
   - same place: the siblings in the same folder, route group, controller,
     service or module;
   - same role: the DRY role search (other forms, other list endpoints,
     other jobs);
   - same history: the files that most often change with the changed file
     (`git log --format= --name-only -n 30 -- <file>`).

   Read the closest two or three. None found → `no analogue`, with the
   searches that found none.
2. **How it is built:** the helpers, base classes and abstractions the
   analogues use; the layers a call passes through (controller → service →
   repository, component → composable → API client); data flow and state;
   error handling and the response or error shape; naming, file placement,
   size, i18n and styling.
3. **What it enforces:** validation of the same inputs; authentication,
   permission, ownership and tenant or region scoping; which states allow
   the action and which state follows; calculations and rounding (prices,
   totals, dates, time zones); defaults, limits and edge cases (empty, null,
   zero, duplicate); side effects the analogues always do (transaction,
   audit log, event, cache clear, notification).
4. **Divergence:** each difference is a finding that names the change's
   line and the analogue's line. A rule the analogues apply and the change
   skips or applies differently, so the behavior differs → `critical`; a
   different way of building the same thing → `major`.
5. **Not a finding:** a difference the change makes on purpose, when the
   briefing, the request or a comment says why; name it in the report. When
   the analogue is the one that breaks a rule from § 2, say so and do not
   copy it. When the analogues disagree among themselves, name the pattern
   most of them follow and the one the guides back; the change follows
   that one.

### Language and framework best practices

Check against the rules from step 2: idioms, naming, file placement, where
logic lives (component, hook or composable, util, service, store), typing,
framework rules (reactivity, SSR safety, hook rules), styling, i18n.

### Common best practices

Language-independent; a guide from step 2 overrides any item.

- One job per function; guard clauses over deep nesting; size limits from the
  guides, else flag a function past ~50 lines or 3 nesting levels.
- Names say what a thing is; no abbreviations the reader must decode.
- Errors: none swallowed (empty `catch`, a log-only `catch` on a user action);
  a user action shows its failure; busy flags cleared in `finally`; no
  un-awaited promise from a user event.
- No dead code, commented-out code, leftover debug output, or `TODO` without
  an owner.
- Comments say why, never narrate what.
- Security basics: no secrets in code, input validated at boundaries, no SQL,
  shell or HTML built from input by string concatenation.
- Environment values (URLs, hosts, ids) in config, not in code.
- Lists bounded end to end, server and UI (§ 1 List chain).
- Outside calls, abuse limits, sessions, submits, loading, empty and error
  states, logs: [general.md § Outside calls](guides/general.md#outside-calls)
  to § Logs and error capture.
- Changed behavior has a test when the repo tests that area.

## 4. Parallel agents

Count the files after scope expansion. Five or fewer: run everything inline.
More than five: start four read-only agents in one batch, one per sweep,
each given its sweep, the file list, the repo root and the guide paths:

| Sweep | Owns | Returns |
| --- | --- | --- |
| DRY + SSOT | both sweeps | commands run and their hits; candidates with a comparison per added file |
| Pattern and logic | pattern and logic check | the analogues of each changed unit with the searches that found them; divergences with the change's and the analogue's file:line, proposed severity |
| Language | language check | violations with file:line, rule source, proposed severity |
| Common | common check | violations with file:line, rule source, proposed severity |

**Which agent**, whatever model the session itself runs:

- Claude: this plugin's agent `ez-core:code-checker` (the Agent tool's
  `subagent_type`). Its file sets the model, the effort and the read-only
  tools and preloads this skill, so the call names no model and the prompt
  holds only the four things above.
- Codex: read-only agents on `gpt-6.1-terra`, named when they are spawned.
- Cursor: read-only agents with no model set, so they follow the Auto
  picker.

Agents return unnumbered items. The main agent alone resolves the scope,
merges (dedupes, settles severity, numbers the findings), fixes, asks and
writes the audit file. No agent writes the report.

## 5. Severity

The guide's severity table wins when one exists. Else:

| Severity | Meaning |
| --- | --- |
| `critical` | wrong behavior, or copies or owners that already disagree |
| `major` | a clear rule break or near-term maintenance pain; fix before merge |
| `minor` | real but low impact |
| `nit` | style or preference only |

## 6. Clean-bill gate

Report "no findings" only when every item holds; otherwise report **audit
incomplete** and what is missing:

1. Sweep evidence recorded (commands and what they returned).
2. Reuse table filled: one row per added file or symbol, or `No added files
   or symbols in scope.`
3. Every applicable guide opened and read this turn, listed by path.
4. Each changed unit compared with its analogues for how it is built and
   what it enforces, each analogue named by path, or `no analogue` with the
   searches that found none.
5. List chain traced for every list in scope, each link named with its
   bound (page, cap or batch), or `No lists in scope.`
6. All five checks run on the changed lines. The task briefing explains why
   code changed; it never replaces the audit.

## 7. Fix and ask

After the merge, worst first.

- **auto-fix on (default):** apply every fix that is obvious from the rule
  and the code, including ones that remove, rename or move code; invoking
  check-code approves those. Then run the project's lint and type-check
  scripts on the touched files, on the machine and with the command the
  user's rules name for them, and fix what they report. Report the fixes in
  one short summary, then ask about the rest.
- **auto-fix off:** no fix before the user answers `fix` on that finding.
- **Not obvious:** two reasonable fixes exist, the fix changes a public API
  or behavior, or it changes what the user sees.
- **Visible changes are checked on screen first** (an icon, a component swap,
  spacing): render the current element and the replacement side by side at
  the same size and color; the question says whether they match exactly.

One question per message, in this shape:

```text
Finding N of M — should we fix this?

<What is wrong, naming the file. What the fix would change.>

1. fix
2. skip
3. tell me more
4. wdyr
```

- N and M count only the findings asked about, never ones already fixed.
- Two sentences at most: no severity, rule names or code; `tell me more`
  gives those.
- Apply a `fix` at once, confirm in one line, ask the next finding. `wdyr`
  runs the wdyr skill on the finding.
- Stop when the user stops; never dump the remaining findings.
- **Auto-run or auto-pick mode on:** no questions. Each finding runs the wdyr
  skill with `fix` and `skip` as candidates and takes its Option 1 (either,
  never `fix` by default); report one line with the research link. Commit,
  push, deploy and delete are still asked.

## 8. Report and audit file

- **Chat:** the fix summary, then the questions. Nothing else; the full
  report only on request, in the audit file's shape.
- **Audit file:** write it after the first fix and update it after each
  one, per [references/audit-file.md](references/audit-file.md). Nothing
  fixed → no file. Where it goes, first that applies:
  1. the audit command setting: the document `audits/<file name>` of
     `<project>`, saved through the command as the reference says;
  2. the audit folder setting, when that folder exists; set but missing →
     say so in one line, no file;
  3. neither set → no file.
- The audit never commits; commit only when the user asks.

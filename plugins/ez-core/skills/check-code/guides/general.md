# General coding rules

Cross-language conventions for all application code — Vue,
Nuxt, PHP, scripts, and any other language in an app repo.

Framework- or stack-specific guides ([vue.md](./vue.md),
[nuxt.md](./nuxt.md), [hono.md](./hono.md), [laravel.md](./laravel.md), [drizzle.md](./drizzle.md), …) extend this document. They must not contradict it.

> **Scope:** Shared guide that check-code reads next to the repo's own rules.
> Examples below are **recommendations**; the active app repo may differ.

## Non-negotiables

### Comments

- Prefer self-explanatory names and structure over comments.
- Do not narrate what the code does (`// increment counter`).
- Do not add section labels when reorganizing files (e.g. `// 1. Imports`).

### Early return

- Handle invalid input, missing data, and error branches first; `return`
  (or `throw` / `continue` in loops) before the main path.
- Prefer guard clauses over wrapping the happy path in `if (ok) { … }`.
- Keep the success path at the lowest nesting level.

### Function size

- One job per function; target ~25–40 lines for the body.
- Extract helpers, composables, or utils when a function exceeds ~40 lines,
  nests more than 2–3 levels, or mixes concerns (e.g. validate + fetch + map
  + store update).

### Bounded lists

Never return or render a whole collection. A collection is any list that
grows with the data (a table's rows, a user's documents, orders, logs), not a
fixed set such as an enum or a config list. Stack guides say how; this is the
rule.

- **Server:** every endpoint, query or service function that returns a list
  takes a page (cursor or page number) or a limit, and the server caps the
  page size whatever the client sends. A limit only the client sets, or one
  applied after the rows are loaded, is no limit.
- **UI:** a list never renders the whole collection. It shows one page, or
  the first N rows with a "See all" link, pagination or "Load more".
- **Search and filters** run on the server, never by loading every row and
  filtering in the browser.
- **Batch work** (exports, imports, jobs) that must read every row reads it in
  batches (chunk or cursor), never in one query held in memory.
- **Bounded by design** (a fixed enum, a list capped by a business rule)
  counts as fixed only when its cap is in the code: a named constant or a
  schema `max`.

An unbounded list is `critical` (§ Severity): it works on small test data and
freezes the page or the server once the data grows. check-code checks the
whole chain of every list the scope touches, from the UI to the query
([SKILL.md § 1](../SKILL.md#1-scope), List chain).

## Anti-patterns (smells to flag)

- New comments that restate the code or label sections → do not add (see
  **Comments** above).
- Deep `if/else` nesting where guard clauses would flatten the flow → early
  returns at the top of the function.
- Long multi-concern functions (>40 lines or mixed responsibilities) → extract
  helpers or smaller functions.
- A list endpoint, query or service with no page or server-capped limit, or a
  UI list that renders every row it got → **Bounded lists** above.

## Severity (for code audits)

When auditing a change against this guide, rate each finding:

| Severity   | Meaning                                                                                          | Examples                                                                                    |
| ---------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| `critical` | Will cause wrong behavior or data/state corruption, or breaks a hard rule with real consequences | Divergent copies of a money/auth rule; duplicated logic that already disagrees; an unbounded list (§ Bounded lists) |
| `major`    | Clear non-negotiable violation; bugs or real maintenance pain soon — fix before merge            | Function over 50 lines or mixing validate + fetch + map + persist; noisy or misleading comments |
| `minor`    | Real but low-impact — fix when convenient                                                        | Single-purpose function in the 40–50 line range                                               |
| `nit`      | Style/preference, no functional impact                                                           | Naming, member order, wording                                                               |

## Related guides

| Area | Path |
| --- | --- |
| Vue architecture | [vue.md](./vue.md) |
| Nuxt 3 add-ons | [nuxt.md](./nuxt.md) |
| Hono APIs | [hono.md](./hono.md) |
| Laravel | [laravel.md](./laravel.md) |
| Drizzle ORM | [drizzle.md](./drizzle.md) |
| Performance | [performance.md](./performance.md) |
| i18n / Crowdin | [translations.md](./translations.md) |
| i18n — Laravel | [translations-laravel.md](./translations-laravel.md) |
| Notifications | [notifications.md](./notifications.md) |

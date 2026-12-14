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

### Outside calls

- **Timeouts:** every call that leaves the process (HTTP, a third-party API,
  a queue, a database or cache client) sets a connection timeout and a
  request timeout; a library's default is not a timeout
  ([AWS REL05-BP05](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_mitigate_interaction_failure_client_timeouts.html)).
- **Retries:** only for a call that is safe to repeat (idempotent, or sent
  with an idempotency key), with exponential backoff, jitter and a maximum
  number of attempts; never a blind retry of a call with side effects
  ([AWS REL05-BP03](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_mitigate_interaction_failure_limit_retries.html),
  [Google SRE: Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)).

### Abuse limits

- **Rate limits:** sign-in, sign-up, sending a code, password reset and every
  expensive endpoint (generation, export, search) are rate limited on the
  server, per user when there is one, with stricter limits on auth
  ([ASVS 5.0.0](https://github.com/OWASP/ASVS/tree/v5.0.0/5.0/en) 2.4.1,
  6.3.1; [OWASP API4:2023](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption)).
- **Uploads:** the server caps the request body and the file size of every
  upload route, and the unpacked size of an archive; a limit only the client
  checks is no limit (ASVS 5.0.0 5.2.1, 5.2.3;
  [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)).

### Sessions

- A session has an idle timeout and an absolute lifetime, both enforced on
  the server and both named config values (ASVS 5.0.0 7.3.1, 7.3.2;
  [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)).

### Submits

- A submit button ignores clicks while its request is pending, and an action
  that must not run twice (create, pay, send) is also protected on the
  server: an idempotency key or a unique constraint
  ([GOV.UK Button](https://design-system.service.gov.uk/components/button/),
  [AWS REL04-BP04](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_prevent_interaction_failure_idempotent.html)).

### Loading, empty and error states

- Every view that loads data shows a loading state while it waits, an empty
  state that says there is nothing yet and what to do next, and an error
  state with a way to try again; never a blank area
  ([Carbon loading](https://carbondesignsystem.com/patterns/loading-pattern/),
  [Carbon empty states](https://carbondesignsystem.com/patterns/empty-states-pattern/),
  [NN/g empty states](https://www.nngroup.com/articles/empty-state-interface-design/)).
- A route or record that does not exist answers
  [404](https://www.rfc-editor.org/rfc/rfc9110.html#name-404-not-found) and
  shows the app's own not-found page, in its layout, with a way back
  ([GOV.UK Page not found](https://design-system.service.gov.uk/patterns/page-not-found-pages)).
- An unexpected error shows the user a plain message (what happened, what
  to do); the details (stack, query, internal ids) go to the log, never into
  the response (ASVS 5.0.0 16.5.1;
  [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html),
  [NN/g error messages](https://www.nngroup.com/articles/error-message-guidelines/)).

### Logs and error capture

- Server logs are structured (JSON, or the logger's structured fields) and
  each entry carries when, where, who and what; no secrets or payloads
  (ASVS 5.0.0 16.2.1, 16.2.4;
  [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)).
- One last-resort handler logs every unhandled error, and sends it to the
  error tracker when the project has one (ASVS 5.0.0 16.3.4, 16.5.4).

Stack guides say how ([hono.md](./hono.md), [laravel.md](./laravel.md), …);
these are the rules.

## Anti-patterns (smells to flag)

- New comments that restate the code or label sections → do not add (see
  **Comments** above).
- Deep `if/else` nesting where guard clauses would flatten the flow → early
  returns at the top of the function.
- Long multi-concern functions (>40 lines or mixed responsibilities) → extract
  helpers or smaller functions.
- A list endpoint, query or service with no page or server-capped limit, or a
  UI list that renders every row it got → **Bounded lists** above.
- An outside call with no timeout, a retry of a call with side effects, an
  auth or expensive endpoint with no rate limit, an upload with no server
  size cap, a session with no expiry → the sections above.
- A data view with no loading, empty or error state; a submit that can be
  sent twice; an error response that carries a stack or a query → the
  sections above.

## Severity (for code audits)

When auditing a change against this guide, rate each finding:

| Severity   | Meaning                                                                                          | Examples                                                                                    |
| ---------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| `critical` | Will cause wrong behavior or data/state corruption, or breaks a hard rule with real consequences | Divergent copies of a money/auth rule; duplicated logic that already disagrees; an unbounded list (§ Bounded lists) |
| `major`    | Clear non-negotiable violation; bugs or real maintenance pain soon — fix before merge            | Function over 50 lines or mixing validate + fetch + map + persist; noisy or misleading comments; an outside call with no timeout; an auth or expensive endpoint with no rate limit; an upload with no server size cap; no session expiry; an error response that leaks internals |
| `minor`    | Real but low-impact — fix when convenient                                                        | Single-purpose function in the 40–50 line range; a data view with no empty or error state      |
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

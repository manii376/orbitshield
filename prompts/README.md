# Prompt history

Every Claude Code prompt we run is saved here with its result, so we can see what was asked, what came out, and redo or review any step.

## IDs

- Mani's prompts are `M-001`, `M-002`, …; teammate's are `A-001`, `A-002`, …
- Numbers go up in order for each person and are never reused.
- Each prompt also has a short name, e.g. `catalog-propagation-api`.
- A prompt's first line is `Prompt <ID> · <name>`. If a prompt arrives without an ID, Claude Code takes the next number for that person and says so.

## File naming

`prompts/<person>/<ID>_<YYYY-MM-DD>_<task-ID>_<short-name>.md`, for example:

- `prompts/mani/M-004_2026-12-14_M1.1_data-ingestion.md`
- `prompts/teammate/A-001_2026-12-14_onboarding_assistant-opener.md`

`<person>` is `mani` or `teammate`. `<task-ID>` is the Section 10 task ID, joined with `-` when there are several (`M0.2-M0.3`), or `shared` / `onboarding` for work outside the plan.

Each file holds:

- a title line `# <ID> · <task>: <name>`;
- the date, task, branch, PR link and status;
- the exact prompt;
- a **Result** section: what was done, test totals, key numbers and open points.

## INDEX.md

`prompts/INDEX.md` lists every prompt, one row each: ID, date, task ID, name, status (`done` / `pending` / `in progress`) and PR link, newest at the bottom.

It has a **Mani** section and an **teammate** section. Each person adds and updates rows only in their own section, so the two of us never edit the same lines.

## Ownership

`prompts/mani/` and the Mani section of `INDEX.md` belong to Mani; `prompts/teammate/` and the teammate section belong to teammate. This README is shared.

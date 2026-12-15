# Prompt history

Every Claude Code prompt we run is saved here with its result, so we can see what was asked, what came out, and redo or review any step.

## IDs

- Prompts are `M-001`, `M-002`, …
- Numbers go up in order and are never reused.
- Each prompt also has a short name, e.g. `catalog-propagation-api`.
- A prompt's first line is `Prompt <ID> · <name>`. If a prompt arrives without an ID, Claude Code takes the next number and says so.

## File naming

`prompts/<person>/<ID>_<YYYY-MM-DD>_<task-ID>_<short-name>.md`, for example:

- `prompts/mani/M-004_2026-12-14_M1.1_data-ingestion.md`

`<person>` is `mani`. `<task-ID>` is the Section 10 task ID, joined with `-` when there are several (`M0.2-M0.3`), or `shared` / `onboarding` for work outside the plan.

Each file holds:

- a title line `# <ID> · <task>: <name>`;
- the date, task, branch, PR link and status;
- the exact prompt;
- a **Result** section: what was done, test totals, key numbers and open points.

## INDEX.md

`prompts/INDEX.md` lists every prompt, one row each: ID, date, task ID, name, status (`done` / `pending` / `in progress`) and PR link, newest at the bottom.

It has one section, **Mani**.

## Ownership

`prompts/` and `INDEX.md` belong to Mani.

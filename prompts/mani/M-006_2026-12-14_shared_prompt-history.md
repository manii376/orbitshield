# M-006 · Shared: prompt history and numbering

- **ID:** M-006
- **Date:** 2026-12-14
- **Person:** Mani
- **Task:** shared
- **Branch:** mani/shared-prompt-history
- **PR:** https://github.com/manii376/orbitshield/pull/7
- **Status:** done

## Prompt

Original prompt:

```text
Prompt M-006 · Shared: prompt history and numbering

I am Mani. Task: [shared] add numbered prompt history + detailed next steps to our workflow.
Branch: mani/shared-prompt-history

Context: read CLAUDE.md and PROJECT_CONTEXT.md Sections 7, 11, 12.

1. Unzip OrbitShield-prompt-history.zip (in ~/Downloads) into the repo root (prompts/README.md, prompts/mani/).
2. Numbering rule: every prompt has an ID: M-###, numbered in order, and a short name. Files are named <ID>_<YYYY-MM-DD>_<task-ID>_<short-name>.md. Rename the existing files:
   - mani: M-001 (M0.1 github-repo), M-002 (shared claude-workflow), M-003 (M0.2-M0.3 backend-skeleton), M-004 (M1.1 data-ingestion), M-005 (M1.1b-M1.2-M1.3 catalog-propagation-api)
   Add the ID to each file's title line, e.g. "# M-004 · M1.1: Verify httpx2 + CelesTrak data ingestion".
3. Create prompts/INDEX.md: a table with ID, date, task ID, name, status (done/pending) and PR link, one row per prompt, newest at the bottom. Rows go in the "Mani" section.
4. Update prompts/README.md to explain the ID scheme, file naming and INDEX.md.
5. If the M-005 run has finished, fill in that file's Result section (PR URLs, test totals, real-run numbers, open points). Otherwise leave it pending.
6. CLAUDE.md:
   - Ownership: prompts/ and prompts/INDEX.md = Mani.
   - Section 7 workflow, new step 0: "Every prompt starts with 'Prompt <ID> · <name>'. Save the exact prompt to prompts/<name>/<ID>_<date>_<task-ID>_<short-name>.md and add a row to your section of prompts/INDEX.md. If a prompt has no ID, take the next number for that person and tell the user."
   - Last step: "Fill in the prompt file's Result and update its INDEX.md row (status, PR link)."
   - In the log step: "Current status must list the next 3 tasks, each with a one-line description of what it involves and anything it depends on. Log entries mention their prompt ID."
7. PROJECT_CONTEXT.md: add prompts/ to the Section 7 tree and ownership rules; describe the prompt IDs, INDEX.md and the 'next 3 tasks' rule in Sections 11 and 12 (and the 12.3 template's first line becomes "Prompt <ID> · <name>"); add a Section 14 decision row dated today: "Every Claude Code prompt has an ID (M-###/A-###), is saved in prompts/ with its result and listed in prompts/INDEX.md". Bump the version to 1.2.
8. MANI_LOG.md: add an entry for M-006, and rewrite Current status with the next 3 tasks in detail (from Section 10, given what's done).

Don't edit any code. Save this prompt as M-006 under the new rule.
Commit "[shared] Workflow: numbered prompt history, INDEX.md, detailed next steps", push the branch, open a PR with gh, merge it, and report the PR URL.
```

Follow-up (the zip was not found):

```text
Continue M-006 without the zip: write all the prompt files yourself from this session (M-001 to M-006), fill in M-005's Result now, and create A-001 from the text below.

New working rule (add it to CLAUDE.md Section 7 as part of M-006, and follow it from now on):
"Work autonomously. Don't ask for confirmation between steps; make reasonable choices, note them in the log, and do ONE verification at the end (full test suite + a short final report). Stop and ask only for: passwords/logins, deleting files or data, contract changes, or a failure you can't fix."

Everything else in M-006 stays as written. Finish, merge, and report the PR URL.
```

## Result

- PR #7 merged (https://github.com/manii376/orbitshield/pull/7). No code changed; `pytest backend/tests`: 77 passed (the single verification at the end).
- The zip was not found, so the prompt files were written from the session: M-001 to M-006 with exact prompt texts and Results (M-005's Result is complete), 
- `prompts/README.md` and `prompts/INDEX.md` were created; all INDEX links resolve to files whose titles carry the ID.
- CLAUDE.md: `prompts/` ownership rows; Section 7 now has the autonomous-work rule, step 0, the next-3-tasks and prompt-ID rule, and a last step for Result and INDEX.
- PROJECT_CONTEXT.md v1.2: Sections 7, 11, 12 (new 12.5) and 14 updated.
- MANI_LOG: M-006 entry; Current status lists M2.1, M2.2 and M2.3 with their dependencies; API notes cover the pending `load_catalog` contract proposal for B0.2.
- **Open points:**
  - Approve the `load_catalog` default `auto` change with B0.2; then a `[shared]` PR updates Section 8.4.

# M-006 · Shared: prompt history and numbering

- **ID:** M-006
- **Date:** 2026-12-14
- **Person:** Mani
- **Task:** shared (agreed with teammate)
- **Branch:** mani/shared-prompt-history
- **PR:** https://github.com/manii376/orbitshield/pull/7
- **Status:** done

## Prompt

Original prompt:

```text
Prompt M-006 · Shared: prompt history and numbering

I am Mani. Task: [shared] add numbered prompt history + detailed next steps to our workflow. teammate has agreed.
Branch: mani/shared-prompt-history

Context: read CLAUDE.md and PROJECT_CONTEXT.md Sections 7, 11, 12.

1. Unzip OrbitShield-prompt-history.zip (in ~/Downloads) into the repo root (prompts/README.md, prompts/mani/, prompts/teammate/).
2. Numbering rule: every prompt has an ID: M-### for Mani, A-### for teammate, numbered in order per person, and a short name. Files are named <ID>_<YYYY-MM-DD>_<task-ID>_<short-name>.md. Rename the existing files:
   - mani: M-001 (M0.1 github-repo), M-002 (shared claude-workflow), M-003 (M0.2-M0.3 backend-skeleton), M-004 (M1.1 data-ingestion), M-005 (M1.1b-M1.2-M1.3 catalog-propagation-api)
   - teammate: A-001 (onboarding assistant-opener)
   Add the ID to each file's title line, e.g. "# M-004 · M1.1: Verify httpx2 + CelesTrak data ingestion".
3. Create prompts/INDEX.md: a table with ID, date, task ID, name, status (done/pending) and PR link, one row per prompt, newest at the bottom. Mani adds his rows in a "Mani" section and teammate in an "teammate" section, so they never edit the same lines.
4. Update prompts/README.md to explain the ID scheme, file naming and INDEX.md.
5. If the M-005 run has finished, fill in that file's Result section (PR URLs, test totals, real-run numbers, open points). Otherwise leave it pending.
6. CLAUDE.md:
   - Ownership table: prompts/mani/ and the Mani section of prompts/INDEX.md = Mani; prompts/teammate/ and the teammate section = teammate.
   - Section 7 workflow, new step 0: "Every prompt starts with 'Prompt <ID> · <name>'. Save the exact prompt to prompts/<name>/<ID>_<date>_<task-ID>_<short-name>.md and add a row to your section of prompts/INDEX.md. If a prompt has no ID, take the next number for that person and tell the user."
   - Last step: "Fill in the prompt file's Result and update its INDEX.md row (status, PR link)."
   - In the log step: "Current status must list the next 3 tasks, each with a one-line description of what it involves and anything it depends on. Log entries mention their prompt ID."
7. PROJECT_CONTEXT.md: add prompts/ to the Section 7 tree and ownership rules; describe the prompt IDs, INDEX.md and the 'next 3 tasks' rule in Sections 11 and 12 (and the 12.3 template's first line becomes "Prompt <ID> · <name>"); add a Section 14 decision row dated today: "Every Claude Code prompt has an ID (M-###/A-###), is saved in prompts/ with its result and listed in prompts/INDEX.md". Bump the version to 1.2.
8. MANI_LOG.md: add an entry for M-006, and rewrite Current status with the next 3 tasks in detail (from Section 10, given what's done).
9. Notes for teammate in my log: "New rule: prompts are numbered A-001, A-002… and saved in prompts/teammate/ automatically, with your rows in the teammate section of prompts/INDEX.md. Your onboarding opener is A-001. Your Current status will list your next 3 tasks."

Don't edit TEAM_LOG.md or any code. Save this prompt as M-006 under the new rule.
Commit "[shared] Workflow: numbered prompt history, INDEX.md, detailed next steps", push the branch, open a PR with gh, merge it, and report the PR URL.
```

Follow-up (the zip was not found):

```text
Continue M-006 without the zip: write all the prompt files yourself from this session (M-001 to M-006), fill in M-005's Result now, and create A-001 from the text below.

New working rule (add it to CLAUDE.md Section 7 as part of M-006, and follow it from now on):
"Work autonomously. Don't ask for confirmation between steps; make reasonable choices, note them in the log, and do ONE verification at the end (full test suite + a short final report). Stop and ask only for: passwords/logins, deleting files or data, changes to the other person's area, shared-contract changes, or a failure you can't fix."

A-001 file content (prompts/teammate/A-001_2026-12-14_onboarding_assistant-opener.md). Title: "# A-001 · Onboarding: opener for teammate's planning assistant". Note: not a Claude Code prompt; teammate sends it to his Claude chat with PROJECT_CONTEXT.md, MANI_LOG.md and TEAM_LOG.md attached. Result: "(teammate: note what happened.)" Prompt text:

I'm teammate. I've attached 3 files for our hackathon project, OrbitShield:
PROJECT_CONTEXT.md, MANI_LOG.md and TEAM_LOG.md. Mani and I are a two-person
team. Read all three files fully before answering.
Step 1, prove you read them: quote the title of Section 8.2 from
PROJECT_CONTEXT.md and list the task IDs in Phase 0 (Section 10). If you
cannot see any of the files, say so and stop.
Step 2: follow Section 0 of PROJECT_CONTEXT.md for this whole chat.
Step 3: in 5 lines, tell me what we're building and what my role is.
Step 4: from MANI_LOG.md, tell me what Mani has finished and anything waiting
on me ("Requests for teammate").
Step 5: explain the interface contracts (Section 8) in simple words so I can
sign off contracts v1 (task B0.2). Flag anything unclear or risky for the
frontend.
Step 6: write me a Claude Code prompt for task A0.1 (Cesium ion token +
frontend skeleton) using the template in Section 12.3. Do not write the code
yourself.

Also, since teammate's onboarding opener will now be read after your load_catalog contract change: in "Notes for teammate" in my log, list the pending contract change proposal (load_catalog default "auto") and ask him to approve it with his contracts v1 sign-off (B0.2).

Everything else in M-006 stays as written. Finish, merge, and report the PR URL.
```

## Result

- PR #7 merged (https://github.com/manii376/orbitshield/pull/7). No code changed; `pytest backend/tests`: 77 passed (the single verification at the end).
- The zip was not found, so the prompt files were written from the session: M-001 to M-006 with exact prompt texts and Results (M-005's Result is complete), plus A-001 (pending, for teammate).
- `prompts/README.md` and `prompts/INDEX.md` (Mani and teammate sections) were created; all 7 INDEX links resolve to files whose titles carry the ID.
- CLAUDE.md: `prompts/` ownership rows; Section 7 now has the autonomous-work rule, step 0, the next-3-tasks and prompt-ID rule, and a last step for Result and INDEX.
- PROJECT_CONTEXT.md v1.2: Sections 7, 11, 12 (new 12.5) and 14 updated.
- MANI_LOG: M-006 entry; Current status lists M2.1, M2.2 and M2.3 with their dependencies; Notes for teammate cover the prompt rule and the pending `load_catalog` contract proposal for B0.2.
- **Open points:**
  - teammate to run A-001 and fill in its Result.
  - teammate to approve the `load_catalog` default `auto` change with B0.2; then a `[shared]` PR updates Section 8.4.

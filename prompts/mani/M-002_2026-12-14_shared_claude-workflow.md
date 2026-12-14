# M-002 · Shared: Claude chat replaces ChatGPT in the workflow docs

- **ID:** M-002
- **Date:** 2026-12-14
- **Person:** Mani
- **Task:** shared (agreed with teammate)
- **Branch:** mani/shared-claude-workflow
- **PR:** https://github.com/manii376/orbitshield/pull/1
- **Status:** done

## Prompt

```text
I am Mani. Task: [shared] switch our workflow docs from ChatGPT to Claude (chat). teammate has agreed.

Branch: mani/shared-claude-workflow (main isn't protected, but use a branch + PR anyway).

Edit only: PROJECT_CONTEXT.md, README.md, progress/MANI_LOG.md.
Do not edit: TEAM_LOG.md or any code.

Changes:
1. PROJECT_CONTEXT.md: replace ChatGPT with "Claude (chat)" everywhere. Mani and teammate each use their own Claude chat as planning and prompt-writing assistant, uploading PROJECT_CONTEXT.md + both logs at the start of a new chat. Rename Section 0 to "Instructions for the planning assistant (Claude chat)". Update Sections 1, 12.1, 12.2, 12.4 and the Section 14 decision row accordingly, and add a new decision row dated 2026-12-14: "Claude chat replaces ChatGPT as planning/prompting assistant; Claude Code still builds". Bump the file version to 1.1 and last updated to today.
2. README.md: same wording change.
3. MANI_LOG.md: add a top entry for this change; Current status next up stays M0.2.

Done when: grep finds no "ChatGPT" left except in the new decision row; the files still read cleanly. Commit "[shared] Workflow: Claude chat replaces ChatGPT", push the branch, open a PR with gh, merge it, and report the PR URL.
```

## Result

- PR #1 merged. `PROJECT_CONTEXT.md` v1.1: Section 0 renamed; Sections 1, 12.1, 12.2 and 12.4 updated; Section 14 row updated plus the new decision row. `README.md` updated. MANI_LOG entry added.
- grep: "ChatGPT" remains only in the new decision row in PROJECT_CONTEXT.md/README.md. Two mentions in MANI_LOG's original planning entry were kept as a historical record.

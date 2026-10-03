---
name: wrap-up
description: End-of-session bookkeeping for the duplo project — update STATUS.md ("지금", dataset/checkpoint table, decisions), record new hardware facts, run pre-commit on changed files, and draft a commit message. Use when the user says the session is done, asks to tidy up the docs, or asks to commit.
disable-model-invocation: true
allowed-tools: Bash(git status *) Bash(git diff *) Bash(git log *) Bash(uv run pre-commit run *) Read Edit
---

# Session wrap-up

1. `git status --short` and `git diff --stat`. List what changed in this session (code, docs, datasets created outside Git, checkpoints).
2. `duplo/STATUS.md`:
   - "지금" — at most 6 bullets: current stage, latest result, the next decision/task. The SessionStart hook shows this to every future session.
   - "데이터셋·체크포인트" table — add/remove rows for anything created or deleted under `~/.cache/huggingface/lerobot/duplo/` or `duplo/outputs/train/`.
   - "결정된 것" / "결정 필요" — dated entries for decisions the user made or deferred.
3. New measured hardware facts → `duplo/notes/hardware-notes.md` (dated). New upstream change → `duplo/PATCHES.md`. New setup step or pitfall → `duplo/DESKTOP-SETUP.md` §7–8.
4. `uv run pre-commit run --files <changed files>` and fix what it reports.
5. Draft a commit message in the repo's style (`Area: summary` subject, body with measured numbers, which files, test counts). **Commit only if the user says so** ("커밋해"); never push.

---
paths:
  - "duplo/**/*.md"
  - "CLAUDE.md"
  - ".claude/**/*.md"
---

# Writing duplo docs

- `duplo/` docs are Korean. Keep code identifiers, CLI flags, and units as-is.
- Each doc has one job; link instead of copying:
  - `duplo/STATUS.md` — where the project is ("지금" is shown by the SessionStart hook, keep it ≤ 6 bullets), dataset/checkpoint inventory, decisions made / pending.
  - `duplo/DESKTOP-SETUP.md` — setup and the per-session procedure, troubleshooting table.
  - `duplo/PATCHES.md` — every upstream change.
  - `duplo/notes/hardware-notes.md` — physical facts and defect history with dates.
  - `duplo/notes/*-trial.md` — experiment logs.
  - `duplo/archive/` — superseded environments (Mac 0.4.0, WSL2). Never point current procedures there.
- State facts with the date and the measurement (`2026-09-27: p99 1.5 ms`). Mark guesses `추정` and unknowns `아직 모름`.
- When a stage gate passes or a decision is made, update `STATUS.md` in the same commit as the work.
- Markdown tables are formatted by prettier in pre-commit; run `uv run pre-commit run --files <file>`.
- `CLAUDE.md` stays short (< 200 lines); detailed guidance belongs in `.claude/rules/` (path-scoped when it only matters for some files) or `.claude/skills/`.

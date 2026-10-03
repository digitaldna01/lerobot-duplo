# Debugging and claims (always loaded)

On 2026-09-27 a rerun viewer freeze was blamed in turn on a stale viewer, Wayland, and the record reset loop, and project defaults were changed each time; the real cause was a flag added earlier that day. Every wrong guess cost the user a hardware run.

- Before changing a default or writing a cause into the docs: reproduce it, preferably **without hardware** (synthetic data, `--replay`, a scratch script), then change one variable at a time.
- Look at the failing process itself (its threads, CPU, `/proc/<pid>/wchan`, kernel log, register reads) instead of inferring from another component's warnings.
- Say "아직 모름 / not yet known" when it is. Mark inferred causes as inferred in notes (`추정`).
- Driver read-backs are not proof: v4l2 reports the manual exposure it was given even while the JYU2C sensor runs on auto. Measure the effect (frame interval, brightness, position error).
- Hardware facts with numbers go to `duplo/notes/hardware-notes.md` with the date; one-off scripts go to the session scratchpad, reusable ones to `duplo/tools/`.
- If a test fails on a clean checkout, check `git lfs pull` before suspecting code (camera tests need LFS artifacts).

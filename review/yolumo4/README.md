# yolumo, round 4 (1816859: dozes on her own)

- Synced 3 files; backup is `D:\SpiritPal\backup\20261218-0150-before-1816859`, and DEPLOYED_FROM is written. No Lua errors; the pet loads normally (the 2e4e3a9 stack overflow is fixed).
- Settings unchanged (no PoseForce), `PetScale` 1.477. I stood still.

## Result: the doze act now starts, but nothing shows on screen
- **Log: pass.** From about 7.5 min after loading, `小动作：打瞌睡` alternates with `东张西望` every 20–60 s (`log_idle_acts.txt`). The calm timer fix works.
- **Screen: fail.**
  - 01: a 10 fps capture with exact clock times. The log has `打瞌睡` at 01:56:43.6, which is 39.6 s into the capture.
  - The frames from 38.5 s to 47.2 s show open eyes, no bubble, no Z's, and an unchanged rotor.
  - 02 (a 78 s capture covering the 01:54:08 doze) shows the same.
- Likely cause:
  - In `idleacts.lua` `M:update`, while an act is playing, any single frame with `calm == false` sets `fade = 1`, and the act ends 0.3 s later.
  - The same standing drift that used to reset `calmT` (speed briefly > 40 or `idle` < 0.6) now cuts the doze off right after it starts.
  - `look` is probably cut short the same way, but that is not noticeable.
- Suggestion: use the same 1.5 s tolerance for fading an act that is already playing, at least for `doze`.

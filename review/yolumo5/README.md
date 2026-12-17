# yolumo, round 5 (1b15c66: an act fades only after sustained un-calm)

- Synced 3 files; backup is `D:\SpiritPal\backup\20261218-0200-before-1b15c66`, and DEPLOYED_FROM is written. No Lua errors.
- Settings unchanged (no PoseForce, `PetScale` 1.477). I stood still.

## Result: pass
- **First doze:** about 1.5 min after the companion started (02:07:20). After that, `打瞌睡` and `东张西望` alternate every 15–35 s (`log_idle_acts.txt`).
- **01, a 10 fps capture around the 02:08:59.4 doze** (times relative to that log line; the screenshot clock and game log may differ by a few hundred ms):
  - +1.0 s: the first small Z appears.
  - +1.6 s: the eyes are closed and the bubble starts.
  - +2.3 to +3.5 s: the second and third Z's pop up one after another, upper right of the head, reading correctly. The rotor slows down.
  - +5.7 s: the bubble and Z's are still there.
  - +6.0 s: everything is gone and the eyes are open again.
- **02:** a single frame at +4.4 s.
- **Interruptions:** none seen. The doze in 01 runs to its natural end instead of being cut off after a fraction of a second.
  - The log shows the next act each time 30–34 s after a doze (02:07:20 → 02:07:54, 02:08:13 → 02:08:43, 02:08:59 → 02:09:32).
  - That fits a full 7 s doze plus the 9–20 s wait plus a 3 s look.
  - The log has no end-of-act line, so the exact duration comes from the capture.

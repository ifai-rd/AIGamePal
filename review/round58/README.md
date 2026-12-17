# Round 58: 2a0d19d at 120 cm (corridor side-step)

Size set with the settings slider. Restored afterwards: PetScale 1.0, FollowDebug 0, settings.txt identical to before, settings window closed.

- **01 Turn from facing the camera, then run away, 5 times: fixed.** The character is never hidden. She now sweeps out along the right edge of the frame, about 1.0–1.4 s after the turn. She is still large and close to the camera for those frames, but beside him, not in front of him.
- **03 Normal follow (walk 6 times + sprint): smooth.** She stays about 170 cm to the side, with no jerks.
- **02 Shoulder switch right → left: stuck, then snaps.** Log 21:31:45.9–48.7:
  - The anchor moves to 右-174, but the target stays at 右-25 前0 the whole time.
  - Her actual position stays at 右92–99 for about 2.3 s while rising from 高22 to 高80, as if trying to get over him.
  - It then jumps 右92 → 20 → -58 within 0.4 s.
  - On "above", which falls back to the right shoulder, it jumps back from 右-39 to 右99 in 0.2 s.
  - On screen she lingers on the right, then darts across near the camera (3799–4165 ms).

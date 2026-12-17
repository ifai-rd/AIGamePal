# Round 57: edfb66e at 120 cm (slider set through the settings page)

Restored afterwards: PetScale 1.0 (the slider now writes exactly 1.0 at 37 cm), FollowDebug 0, settings.txt identical to before.

- **01 Running toward the camera: fixed.** She stays beside and behind him. Problem 3 (head cut off when he faces the camera) is mostly gone: her head and crown are in frame, with the hair top close to the upper edge.
- **02 Turning from facing the camera to running away: not fixed.** From about 970 ms to 2100 ms she is directly between the camera and the character and hides him almost completely. Follow log at 21:13:41.5–43.9:
  - Just before the turn her actual position is 右101 前0.
  - Right after the turn it is 右92 前-203, and by 21:13:42.1 it reaches 右52 前-259, about 2.5 m straight behind him in his new direction. The camera swings to that same spot.
  - She takes about 2 s to fly back out to 右130.
  - The target point was already 右166 前-38 by 21:13:43.7. The problem is that her actual position lags behind it, and her path back runs through the camera's view.
- **03 Above mode: fixed.** At 120 cm it falls back to the shoulder and she stays in frame.
- **Rebuild warning: fixed.** No `uepet.lua:726` warning after rebuilds.

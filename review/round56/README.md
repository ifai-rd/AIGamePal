# Round 56: 2f4a32b, adjustable model height (37 / 80 / 120 cm)

Height was set with the settings page "模型身高" slider each time; I dragged it in the real window. Settings restored afterwards: PetScale 1, FollowDebug 0, and settings.txt is identical to before the test.

| Height | PetScale written by the slider | Side distance while following | Height of anchor |
|---|---|---|---|
| 37 cm | 0.985 (slider can't land on exactly 1) | ~115 cm | ~60 |
| 80 cm | 2.189 | ~140 cm, ~15 cm behind | ~40 |
| 120 cm | 3.283 | ~170 cm, ~15 cm behind | ~12–25 |

Each image has idle, a 4K close-up, running, shoulder switch (left / above), and the camera whip with quick turns.

Works
- **Slider.** It writes the right PetScale, and the game rebuilds the model about 2 s after release.
- **Following.** At 80 and 120 cm she keeps to the side and slightly behind while running. The follow log never put her in front of the character.
- **Feet and body.** Her feet stay just above the ground, with no sinking. Her horizontal distance from the character stayed at or above ~100 cm except in "above" mode.
- **37 cm.** It behaves the same as before.

Problems (04_h120_issues)
1. **Turning around.** When the character turns from facing the camera to running away, at 120 cm she passes between the camera and the character and blocks him completely for about 0.5 s (1498 ms frame). At 80 cm only her legs sweep through the top of the frame.
2. **"Above" mode is not size-aware.** At 80 cm her head is off screen, and at 120 cm only her legs show.
3. **Character facing the camera.** At 120 cm her head is cut off at the top of the frame, because the anchor is at the side and the camera is low.
4. **Rebuild warning.** Every rebuild (each slider release, and at load) logs one `uepet.lua:726 attempt to index a nil value (local 'st')`. This comes from the land-after-stop code reading `st.still` before `st` exists. It is harmless; the next frame is fine.
5. **Settings window overwrites other changes.** The window writes its own copy of settings.txt from when it opened. FollowDebug 1, which I set with livecfg while the window was open, was reset to 0 on the next slider release.
6. **Can't return to exactly 1.** The slider snaps to whole centimetres: 36 cm gives 0.985 and 37 cm gives 1.012, so it never writes exactly 1.

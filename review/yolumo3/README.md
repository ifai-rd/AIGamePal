# yolumo, round 3 (4246bfb: doze snot bubble + Zzz, PoseForce clears on empty)

Rigged with:

    blender -b -P tools\ue_pet\rig_humanoid.py -- assets\pets\yolumo\yolumo.glb D:\AI\pets\yolumo_out --profile creature --rotor --bake-shading 0.35 --doze-fx --preview

- Rig log: `打瞌睡道具：鼻涕泡、三个 Z 已加上`. Package: 14 animations, 0 errors.
- Game log: `…会眨眼；头顶螺旋桨；打瞌睡有鼻涕泡和 Zzz`. There were no Lua errors.
- Size for the shots: `PetScale` 3.283 (1.2 m).

## Results
- **01, Blender preview:** the bubble sits on the beak tip, the three Z's are above and to the right, and the bubble and Z's clear the rotor.
- **02, awake: pass.** No bubble and no Z's; they are fully hidden.
- **03 and 04, `PoseForce doze` from the front: pass.**
  - Eyes are closed. The bubble comes out of the beak tip, swells and shrinks (breathing), then is gone at the end of each ~7 s loop and starts small again.
  - The three Z's pop up one after another, small to big, at the upper right of her head, and read correctly.
  - The rotor slows down.
- **05 and 06, other camera angles:**
  - I orbited the camera a full circle (72 frames) during doze. She keeps turning to face the camera, so in game I could never get a view of her back.
  - From the side and three-quarter views, the Z group turns toward the camera and reads correctly every time. `ZzzYawSign` = 1 is right; I did not need to try -1.
- **07, `PoseForce` written empty: pass.** The log shows `doze → stand`, and the bubble and Z's disappear. The empty-value fix works.

## Problem: she never dozes on her own
- I stood still for more than 6 minutes with the companion running. The game log shows only `小动作：东张西望` (9+ times in a row, every 20–30 s) and no `打瞌睡`.
- Code reading (idleacts.lua / body.lua):
  - The list is `{ "look", "doze" }`.
  - `doze` is only offered once `calmT >= DozeAfter` (40).
  - Picking `look` twice in a row is not allowed when the list has two entries, so `look` repeating 9 times means `doze` was never available. Therefore `calmT` never reached 40 s.
- Likely cause:
  - `calmT` resets to 0 on any frame where `calm` is false. The pet drifts a little when standing (speed briefly > 40, or `idle` < 0.6), and that resets it.
  - Also, `calmT` does not grow while an act (look, 3 s) is playing.
- Suggestion: count calm time with some tolerance (e.g. reset only after `calm` has been false for > 1 s, or use the player's idle time), and keep counting during `look`.
- Also: `DozeAfter` / `DozeDur` are copied into the act config when the pet is built, so changing them live in settings.txt has no effect. I tried `DozeAfter 5` live and nothing changed.

## State after the test
- The new Yolumo package stays installed. The previous package is in `D:\AI\pets\yolumo_pak_v2`, and the previous rig output in `D:\AI\pets\yolumo_out_v2`.
- Synced 10 files; backup is `D:\SpiritPal\backup\20261218-0110-before-4246bfb`, and DEPLOYED_FROM is written.
- `PetAsset` Yolumo, `PetScale` 1.477; settings.txt is identical to before the test.

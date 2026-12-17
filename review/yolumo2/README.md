# yolumo, round 2 (fc1f827: PR 75 rotor + baked shading, includes PR 74)

Rigged with:

    blender -b -P tools\ue_pet\rig_humanoid.py -- assets\pets\yolumo\yolumo.glb D:\AI\pets\yolumo_out --profile creature --rotor --bake-shading 0.35 --preview

- Rig log: `头顶螺旋桨：已加上`, `烘明暗：强度 0.35，平均变暗 0.197，最暗 0.65`. The preview worked without Pillow.
- Package: 14 animations, 0 errors.
- Game log: `模型大小(厘米) 21.5×31.8×50.3 … 会眨眼；头顶螺旋桨`. There were no Lua errors or warnings.

## Results
- **Rotor: works.**
  - Sits centred on top of the head, with no gap between the base and the head (05, 06).
  - Follows the head while hovering, flying fast (07) and dozing (08).
  - Spins in all three states: the blade angle changes every 100 ms frame (06).
  - My screen capture runs at only 10 fps, while the configured speed is 2.5 rev/s hovering and 6 rev/s fast, so these frames cannot show the real speed or whether it looks like it spins backwards. To the eye in game it just spins. I left `RotorHz`, `RotorFastHz` and `RotorAxis` at their defaults; it is neither tilted nor wobbling, so Y is correct.
- **Baked shading: a clear improvement.**
  - The Blender before/after (01, same framing) and in game (03, 1.2 m) show darker underarms, neck, belly edge, thighs and the back side of the body.
  - She now has volume instead of a flat sticker look.
  - The old and new shots in 03 are from two different game loads, so the spot differs (the game spawned in a different place). Size and side angle match.
- **PR 74 pose fixes: fixed (02).** Stretch now opens the arms to a V outside the head. Scratch keeps the hand beside the head, not inside it.

## New problem
- **04: blink shows a hollow socket.** Blink squashes the eyeball, and this exposes an empty hole with a dark rim behind it. There is no eyelid. It reads as "the eye fell in" rather than "closed".
  - Fix A: model an eyelid, or a skin-coloured lid shell over the eyeball for GPT.
  - Fix B: in the rig, close a lid shape instead of scaling the eyeball.
  - It was only visible at 1.2 m. At the default size it is too small to notice.

## Bug found while testing
- An empty value cannot clear `PoseForce` live. `PoseForce<Tab>` with an empty value is skipped in `livecfg.lua` (line 95: `STR[k] and (v ~= "" or REBUILD[k])`), so the forced pose (`doze`) stayed.
- Workaround: write a non-pose value such as `none`, then delete the key.
- Suggestion: let an empty value clear the key for all `STR` keys, not only `REBUILD` ones.

## State after the test
- The new Yolumo package stays installed. The old package is in `D:\AI\pets\yolumo_pak_v1`, and the old rig output in `D:\AI\pets\yolumo_out_v1`.
- `PetAsset` is `Yolumo`, `PetScale` is the owner's 1.477, and `FollowDebug` is 0. `PoseForce` is cleared and her poses switch again.
- settings.txt is identical to before the test.

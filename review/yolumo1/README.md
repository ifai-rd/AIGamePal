# yolumo, round 1 (main 07d89f9: PR 72 model + PR 73 rig)

Rigged on the gaming PC:

    blender -b -P tools\ue_pet\rig_humanoid.py -- assets\pets\yolumo\yolumo.glb D:\AI\pets\yolumo_out --profile creature --preview

Then packed with `build_pet_pak.ps1 -Name Yolumo -WithMaterial`, and `PetAsset` set to `Yolumo` in game.

The game log reads:

    虚幻模型 Yolumo：不受光材质 1 槽，贴图 T_Yolumo；模型大小(厘米) 25.1×31.8×44.2；转骨头动（head arm_l arm_r leg_l leg_r）
    姿势表 pose_yolumo：有

There were no Lua errors or warnings.

## Images
- 01–03: Blender previews (key poses, 4-view flying pose, all 16 actions).
- 04: default size (PetScale 1), camera turned 0/90/180/270°.
- 05–07: 1.2 m (PetScale 3.283). The camera is turned around her, then a front close-up and a side profile.
- 08–10: flying away (back and side views), running toward the camera, and flying at default size.

## Shape problems (for GPT)
1. **Stretch (伸懒腰), 01 and 03.** Both upper arms go straight up and sink into the sides of the head, which gets squeezed between them. The arms need to stay outside the head, or the head should be wider than the arm path.
2. **Scratch (挠头).** The hand goes into the top of the head instead of resting on it.
3. **Wave, 03.** The raised arm looks thin and stretched along its whole length; there is no visible elbow.
4. **Flying side view, 01 bottom row and 02.** The legs swing far back, and the thigh-to-hip area stretches into a long tube. In game (08) this is less obvious, but it shows when she turns sideways.
5. **Standing in game (04–07): good.** The body is a clean pear shape with no tears or seams, the belly patch edge is clean, and the back is smooth.

## Texture problems (for GPT)
6. **Hands and feet.** Yellow fades into dark brown over a wide, blurry band (06 close-up, both hands; feet in 07). At 1.2 m it reads as dirt, not paws. A sharper edge, or a lighter orange-brown, would look cleaner.
7. **Eyes and mouth: fine.** Green ring, black pupil, small highlight, thin mouth line. There are no seams or stretching on the head or back texture.

## Game-side notes (for us, not GPT)
- She uses the unlit material, so in game she is a flat, very saturated yellow with no shading. Next to the dark scenery she looks pasted on. In Blender she has soft shading. We may want a darker or less saturated texture variant, as we did for Aurelia.
- **Pose table and motion: working.** `pose_yolumo` is read. Stand ↔ flyfast switches happen. She bobs in the idle float. Shoulder switches right → left → above all work.
- **Blink: not confirmed.** The eye bone is found (`眨眼：眼睛骨头原来的缩放 26.88`), but she kept moving, so my 15 s still capture could not show a closed eye.
- **Facing.** When standing, she always turns to face the camera or the character, so the only in-game back view is while flying away (08).
- **1.2 m follow.** While he runs away, she sits in the bottom-right corner, partly out of frame (08, 1.4–4.8 s).

## Tooling notes
- **Preview needs Pillow.** `--preview` crashes at `action_sheet` with `No module named 'PIL'`, because Blender 5.3's bundled Python has no Pillow. I worked around it by installing Pillow into `D:\AI\pets\pylib313` and running Blender with `PYTHONPATH` set to it and `--python-use-system-env`.
- **Packing still hits the material conflict.** `MAI_Character already exists` came up again. I moved the old `.uasset` aside, as before.

## State after the test
- `PetAsset` is left at `Yolumo`, as the owner asked, and `PetUnlitSatSet` is removed (it would swap in Aurelia's texture).
- `PetScale` is back to the owner's own `1.477`, and `FollowDebug` is `0`.
- Aurelia's values, to switch back: `PetAsset AureliaR48`, `PetUnlitSatSet AureliaR53S`. Everything else is unchanged.

# Round 55: life-size comparison (settings only, all restored afterwards)

The model is exported at 43 cm. Live settings are Scale 0.85 and PetScale 1, so she is about 37 cm in theory. Measured against the character (~178 cm) at the same depth, she is about 40 cm.

| Size | PetScale | Follow distance that works |
|---|---|---|
| Current ~37–40 cm | 1 | SideOffset 110, HeightOffset 60 (unchanged) |
| 120 cm | 3.3 | SideOffset 170, HeightOffset 20, PetFootOffset 60 |
| 160 cm | 4.4 | SideOffset 220, HeightOffset 20, PetFootOffset 90 |

- 01–03: idle, close-up (4K crop) and running for each size. Variant "a" keeps the original offsets: with HeightOffset 60 her head goes off the top of the screen at 120 and 160 cm.
- 04: face close-ups at 37 / 120 / 160 cm, side by side.

Findings
- **Detail.** At 120 and 160 cm the face and texture are much clearer, but the low-poly edges show: angular hair strands and jagged silhouette edges. The texture itself is not blurry.
- **Running.** When running she flies ahead of the character in the middle of the path, so at 120 and 160 cm she blocks the view ahead.
- **Camera clip.** When the character turned around, she passed right next to the camera and filled the frame with her legs (one frame each at 120 and 160 cm).
- **Scenery.** At 160 cm her feet sink into bushes beside the path, and she takes up about a quarter of the screen.
- **Frame rate.** 98–99 fps at 160 cm, 98 fps at the current size, so no change.
- HeightOffset has a minimum of 20, so for the large sizes I also had to use PetFootOffset to lower her.

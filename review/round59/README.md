# Round 59: 9064c48 (shoulder switch goes around behind him)

Size set to 120 cm with the settings slider, then back to 37 cm. Restored afterwards: PetScale 1.0, FollowDebug 0, settings.txt identical to before, settings window closed.

- **01 Shoulder switch on the path, 120 cm, 2 runs: fixed.** Right to left reaches the new side in about 1.3–1.7 s. There is no 2 s stall and no snap.
  - Path: she rises a little and swings out past the far side of him (前 +76 to +98), then comes back down beside him.
  - Largest move is about 130 cm per 0.2 s, roughly 13 cm per frame at 50 fps.
  - "Above" falls back to the right shoulder the same way.
  - In run 1 the left-shoulder spot was partly outside the left edge for about a second.
- **02 Next to the bamboo and water, 120 cm: OK.** The ray is blocked by 85% here. Her left-shoulder position settles closer in (右-99 前38), and the switch still goes around behind him without sticking.
- **03 Turn from facing the camera, then run away, 120 cm, 2 runs: still fixed.** He is never hidden.
- **04 Shoulder switch at 37 cm: unchanged.** The move is smooth. The camera was tilted up in this spot, so she is small near the top of the frame.
- There were no WARN or ERROR lines in the log.

# Round 54: f47e3a1 (7a8c711 always-land-when-standing + BodyClearance)

Settings were normal throughout (PetScale 1, SideOffset 110). FollowDebug was turned on only for the clip test and set back to 0 afterwards.

- **01 walk and stop.** Walked a few steps and stopped, 7 times in total. In the log, every "飞行 → stand" lands 0.2–0.7 s after the key is released, and every stop ends in stand. She was never left flying while the character stood. In some short walks she did not take off at all.
- **02 sprint and stop.** Sprint about 2 s, then stop. The log shows 飞行 → flyfast → stand. By about 3.6 s her legs hang straight down with no lifted foot.
- **03 shoulder switch.** Ctrl+F10 three times (right → left → above → right). Going right to left she swings round behind him. Minimum horizontal distance is 54.6 cm (BodyClearance 55) at head height. In "above" mode she sits 130 cm up, above the 95 cm cylinder top.
- **04 camera whip.** 180° camera whip and back. Her distance stays at 110–116 cm, with no jump.
- **05 quick turn.** S, W, S quick turns in place. Distance stays at 104–125 cm. She never passes through his body.

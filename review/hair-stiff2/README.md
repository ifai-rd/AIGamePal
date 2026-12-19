# 头发调软后，2026-12-19

代码 fe9cd94（双马尾第 4、5 节也飘，日志“飘荡 18 根”，原来 14 根）+ 模型 085acc6，PetScale 3.5。
设置：HairSpringDamp 0.4，HumanFlowAmp 1.6，HairFlapDeg 8，HumanFlowPerFrame 6。05 另外加了 HairWindMul 1.2（默认 1.8）。拍法和 review/hair-stiff 一样。

和 hair-stiff 对比
- 双马尾比之前软：下半截会弯，发梢甩动的方向和上半截不同，不再像一根棍子；站着时有缓慢的摆动（02）。
- 停下：双马尾跟在身后，约 1 秒平滑落下，然后轻轻摆几下停住。没看到顿两下或抖动（04），所以没再试 HairSpringDamp 0.55。
- 走动（03，HairWindMul 默认 1.8）：飞得快时两条双马尾往上翘成 V 字，还是有点像硬翅膀。05 把 HairWindMul 降到 1.2，双马尾往两边斜着展开、发梢向下弯，自然一些。不过两次的飞行速度不完全一样。
- 穿模：这几组里没看到发梢穿进身体或裙子。
- 刘海、鬓发、后脑仍然不动，这部分要加骨头或改模型。
现在留着的设置：HairSpringDamp 0.4、HumanFlowAmp 1.6、HairFlapDeg 8、HairWindMul 1.2，PetScale 3.5。

# 左右手排查（代码 01c544c + 模型 28d0a9f），2026-12-19

PetScale 3.5，HumanIdleTurnToCamera 180，PoseDebug 1。PoseForce 依次 stand → talkb → stand，各等 3–5 秒。
- posedebug.log：日志里所有“姿势排查”行，原样（去掉时间戳前缀）。
- 01：PoseForce stand。左边是 HumanLayerSwayScale 默认值，右边临时设为 0。
- 02：左边那张的两手放大。

现象：两张图里两只手都不对称，和摇摆开关无关。她的右手（画面左）掌心朝里，看到的是手的侧边；她的左手（画面右）手背朝前、四指朝下，掌心朝后。
日志：各骨头读回的实际朝向和应为朝向相差 0–7°（四元数正负号相反算同一个朝向）。

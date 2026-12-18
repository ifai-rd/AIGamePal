# 说话手势第三版实机（PR 103 a264d52，2026-12-19）

重绑：关键姿势 hover flyfast talk talka talkb talkc talkd talke stand wave stretch scratch doze；5 槽 0 error；pose_velissea.lua 与分支只差舍入（1301 个数，最大差 1e-4）。

- 01 站姿（PetScale 3.5，PoseForce stand 拍完即删）：双手垂在裙边，掌心朝大腿，手指弯着。因为裙摆蓬，手落在裙面外侧，手臂离身体约 20°。
- 02 左：站姿近景；右：说话时一只手掌心朝下往下压（talkd），另一只伸出；手腕翻转处没有拧成麻花。
- 03/04：让陪伴说了三句（Ctrl+Alt+N），每 0.5 秒一张。
- 日志：第一句 stand→talka→stand；第二句 stand→talka→talke→stand；第三句 stand→talka→talkb→stand。每句开头都是 talka（伸右手），后面随机。
- 没看到手穿进身体、裙子或头发。测试设置已还原。

## 右手/左右不对称排查（0c7fafd，PetScale 3.5，HumanIdleTurnToCamera 180 让她正对镜头）
05_front_symmetry.jpg 四张正面：
- A 站着待机、PoseSkipSame=1（默认）：左右不对称——她的左手（画面右）往外张、掌心朝前，右手垂在身侧掌心朝里。
- B PoseForce stand、PoseSkipSame=1：景深糊，两手都略外张，大致对称。
- C 站着待机、PoseSkipSame=0（切换姿势时全设骨头）：两手都垂在裙边、掌心朝里，对称。
- D PoseForce stand、PoseSkipSame=0：对称。
结论：不对称来自「切换姿势时跳过不变骨头」（skipSame）——某只手臂留在了上一个姿势（说话/飞行）的角度没被设回 stand。PoseSkipSame=0 就对称。
骨头角度读数（GetBoneRotationByName）没做：需要往游戏 Lua 里临时加读数代码，截图已能定位。
另：即使对称，因为裙摆蓬，手落在裙面外，手臂离身体约 15–20°，不像主角那样贴身垂手。
测完 PoseForce、PoseSkipSame、HumanIdleTurnToCamera 已删，PetScale 回 1.65，settings 与测试前逐行一致。

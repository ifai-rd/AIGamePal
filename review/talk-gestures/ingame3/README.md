# 说话手势第三版实机（PR 103 a264d52，2026-12-19）

重绑：关键姿势 hover flyfast talk talka talkb talkc talkd talke stand wave stretch scratch doze；5 槽 0 error；pose_velissea.lua 与分支只差舍入（1301 个数，最大差 1e-4）。

- 01 站姿（PetScale 3.5，PoseForce stand 拍完即删）：双手垂在裙边，掌心朝大腿，手指弯着。因为裙摆蓬，手落在裙面外侧，手臂离身体约 20°。
- 02 左：站姿近景；右：说话时一只手掌心朝下往下压（talkd），另一只伸出；手腕翻转处没有拧成麻花。
- 03/04：让陪伴说了三句（Ctrl+Alt+N），每 0.5 秒一张。
- 日志：第一句 stand→talka→stand；第二句 stand→talka→talke→stand；第三句 stand→talka→talkb→stand。每句开头都是 talka（伸右手），后面随机。
- 没看到手穿进身体、裙子或头发。测试设置已还原。

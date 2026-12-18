# 说话手势实机（PR 103 claude/talk-gestures 8158219，2026-12-19）

薇莉瑟 v3.1 用该分支 rig_humanoid.py 重绑（关键姿势 hover flyfast talk talka talkb talkc stand wave stretch scratch doze），打包 0 error，生成的 pose_velissea.lua 和分支里的只差舍入（最大 1e-4）。
PetScale 2.8 拍照，竹林栈道。talka/talkb/talkc/stand 用 PoseForce 摆出；full_tg_stand 是让陪伴真说一句话时拍的。

- 站姿：手臂垂在身侧，肘微弯，手在大腿旁，手指收拢、不再张开。
- talka：伸出一只手，掌心朝上，肘弯，手指自然弯。talkc：另一只手抬到胸前。talkb：两手过渡。
- 真说话时日志：飞行 → talka → talkb → talkc → stand，每段约 0.9 秒切换。
- 没看到手穿进身体、裙子或头发。

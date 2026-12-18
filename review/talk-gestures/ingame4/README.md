# 切换姿势全设骨头（a548f78）实机验证，2026-12-19

只换 uepet/body/config.lua（包仍是 a264d52 那版），settings 里本来就没有 PoseSkipSame。
HumanIdleTurnToCamera 180 + PetScale 3.5，让陪伴说一句（Ctrl+Alt+N），说完约 14 秒后正面拍，连做 3 次：
- 01：三次停下后都左右对称，两手垂在裙边、掌心朝里，没有一只手停在比划角度。
- 日志：stand→talka→stand→talkc→stand；stand→talkc→stand；stand→talkc→talka→stand；stand→talkc→stand→talke→stand。没有 Lua 报错。
- 帧率：截图和操作没感觉到卡顿（没有帧率计数，只是目测）。

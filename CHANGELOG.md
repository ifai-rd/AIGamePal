# 更新日志

版本号：游戏内 mod 和陪伴程序一起发版，`主版本.次版本.修订`。

## 未发布
- 待合并：PC 实机上已验证的改动（四种飞行姿态、战斗防遮挡、攻略强制检索、回复长度限制、CPU 限核），见 docs/MERGE-NOTES-1.3.md

## 1.3.1
- 本地攻略包 companion/guides/（Boss 打法、战斗基础、真结局与易错过、养成道具，注明出处）

## 1.3.0
- 设置页面（companion/settings.bat / 托盘“设置…”）：角色、形象、声音、灵智、战斗与跟随、按键
- 游戏内实时设置：runtime/settings.txt，每 2 秒读取，不用重进游戏（livecfg.lua）
- 角色改动存 persona.local.toml，程序改动存 config.local.toml，“恢复默认”= 删除这些文件
- 默认大模型改为 qwen3.5:4b（实测 4K 下游戏 5.7GB + 4b 3.8GB，12GB 显卡有余量）

## 1.1.1
- 每帧刷新（UE4SS LoopInGameThreadAfterFrames），用游戏帧间隔驱动动画；扇翅频率按帧率限速；每帧引擎调用从约 18 次降到约 7 次

## 1.1.0
- 语音识别默认 SenseVoice Small（带情绪识别），Whisper 备用；可选 Qwen3-TTS；Python 3.12

## 1.0.0
- 首个版本：UE4SS Lua 飞行精灵、头顶气泡、游戏事件导出；桌面陪伴程序（语音对话、吐槽、找攻略、悬浮立绘）

# 薇莉瑟 v3.2（脸部加密）实机，2026-12-19

代码 a548f78（claude/talk-gestures）+ 模型 28d0a9f（PR 104）。
- 绑骨：a548f78 的 rig_humanoid.py（和 a264d52 同一份），--tex-vivid 0 --warm-whites 0。部件分类 head 14582 顶点（v3.1 是 7079），腿 399/399，眼睛 375/375；手 L/R 掌心朝向和 v3.1 相同；5 槽 Cloth Hair Metal Skin SkinBody。打包 0 error。
- 生成的 pose_velissea.lua 和仓库 a548f78 只差舍入（1301 个数，最大差 1e-4，结构相同），游戏里用仓库版（本来就在）。
- 拍法：HumanIdleTurnToCamera 180、PetScale 5，同一存档点竹林栈道。v3.1 先拍，换包重启后拍 v3.2，光线位置基本一致（太阳角度有点不同）。

结果
- 01 脸：v3.1 脸颊到下巴是几块平面，受光后一块亮一块暗，下巴尖。v3.2 下巴收圆，脸颊过渡平滑，大块明暗折角基本没了；眼睛下方到脸颊还有一点平面感。
- 02 眨眼：BlinkEvery 临时 0.6 秒，拍到闭眼帧，眼睑合上是睫毛线，没有眼珠或眼片穿出脸。
- 肤色/材质：和 v3.1 一样（Skin 主角皮肤材质 + SkinBody 女匪材质 1.15,0.9,0.95），腮红在，不黄不灰不绿。
- 04 全身站姿、05 说话时每 0.25 秒一张（日志 stand→talkc→talkd→stand）：手臂左右对称，没看到穿模。
测完 PetScale 回 1.65，HumanIdleTurnToCamera、BlinkEvery 已删，settings 与测试前逐行一致。

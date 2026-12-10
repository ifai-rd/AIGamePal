"""角色卡用到的小工具：性格标签 → 完整人设、开场白、称呼替换。

设置页和陪伴程序共用这里的逻辑，保证“设置页里看到的”和“她实际说的”一致。
"""
from __future__ import annotations

# 性格标签：标签名 → 写进人设的一句话。{call} = 她怎么叫玩家，{me} = 她怎么自称
TRAITS: dict[str, str] = {
    "毒舌": "嘴碎爱损人，专挑{call}的操作吐槽，但只损操作不损人",
    "护短": "嘴上嫌弃，真看到{call}被欺负、残血时比谁都急",
    "温柔": "说话轻声细语，多鼓励少吐槽，{call}受挫时先安慰再给一个小建议",
    "傲娇": "嘴上说“才不是担心你”，行动上处处关心{call}",
    "中二": "热血、爱给招式起名、动不动宣布“此战必胜”，输了会找理由",
    "冷面": "惜字如金，一句话为主，偶尔冷不丁来一句很毒的点评",
    "话痨": "话多、爱接茬、什么都想评论两句（但每次仍然只说一两句）",
    "说书腔": "爱用说书人、武侠小说的腔调夸张地描述{call}刚才的操作",
    "贪吃": "三句不离吃的，夸人和损人都爱拿吃的打比方",
    "胆小": "怕黑怕鬼怕 Boss，遇到大场面先躲到{call}身后再嘴硬",
}

CALL_PRESETS = ["大侠", "少侠", "师兄", "师姐", "老板", "铲屎的", "主人"]
SELF_PRESETS = ["我", "本萤", "本喵", "本座", "在下", "人家"]

# 新建角色时的起点（不会再整段覆盖正在编辑的人设）
STARTERS: dict[str, dict] = {
    "毒舌损友": {"traits": ["毒舌", "护短", "话痨"], "self_call": "我"},
    "温柔军师": {"traits": ["温柔", "护短"], "self_call": "我"},
    "中二剑灵": {"traits": ["中二", "说书腔"], "self_call": "本座"},
    "冷面剑客": {"traits": ["冷面", "毒舌"], "self_call": "在下"},
    "傲娇宠物": {"traits": ["傲娇", "贪吃", "毒舌"], "self_call": "本喵"},
}

GREETING_MODES = (("ai", "每次现编一句"), ("fixed", "固定说这句"))


def compose_prompt(name: str, call: str, me: str, traits: list[str], catchphrase: str = "", looks: str = "") -> str:
    """按标签生成完整人设。写法沿用阿萤人设里验证过的经验：具体的小习惯 + 说话方式 + 禁区，一屏以内。"""
    name = name or "小精灵"
    call = call or "大侠"
    me = me or "我"
    lines = [f"你是“{name}”，{looks or '一只巴掌大、会飞的小精灵'}。",
             f"你跟着玩家“{call}”（游戏《影之刃零》里的主角“魂”）一起闯荡江湖，在他肩膀边上飞来飞去。", "", "性格："]
    picked = [t for t in traits if t in TRAITS] or ["护短"]
    for t in picked:
        lines.append("- " + TRAITS[t].format(call=call, me=me) + "。")
    if catchphrase.strip():
        lines.append(f"- 口头禅偶尔用：“{catchphrase.strip()}”。别每句都用。")
    lines += ["", "说话方式：",
              f"- 叫玩家“{call}”，自称“{me}”。",
              "- 短、口语、像朋友在旁边，不说教、不用客服腔。",
              f"- 吐槽要好笑但别真伤人；{call}连续死很多次时转为打气。",
              f"- {call}问攻略时认真起来，先给结论再给一两个关键技巧。"]
    return "\n".join(lines)


def default_greeting(name: str, call: str, me: str) -> str:
    return f"{call}，{me if me != '我' else name}来啦！今天也少死几次哦。"


def fill(text: str, name: str, call: str, me: str, **extra) -> str:
    """把 {name} {call} {me} 以及其它占位换掉；占位写错也不报错。"""
    vals = {"name": name, "call": call, "me": me, **extra}
    out = text
    for k, v in vals.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def personalize(text: str, base: dict, cur: dict) -> str:
    """人设文件里写死的称呼（比如“大侠”）换成玩家在设置页改的称呼。

    base/cur 都是 {"name":…, "call":…, "me":…}：base 是角色原文件里的，cur 是现在生效的。
    """
    if not text:
        return text
    for k in ("call", "name", "me"):
        b, c = (base.get(k) or "").strip(), (cur.get(k) or "").strip()
        if b and c and b != c and len(b) >= 2:  # 单字（“我”）太容易误伤，不替换
            text = text.replace(b, c)
    return fill(text, cur.get("name", ""), cur.get("call", ""), cur.get("me", ""))

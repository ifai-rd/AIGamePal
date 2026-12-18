"""清空聊天记录（12-18 站长：设置页加个按钮）。

清掉的：她和你聊过的话（这次开着时的对话上下文）、你让她“记住”的事、“上次玩到哪”。
留着的：游戏记录（死了几次、Boss 挑战档案、称号）、她学会的 Boss 名字和地名、你的攻略偏好（防剧透等）。

设置页可能和陪伴程序是两个进程：这里先把记忆文件改掉，再留一个标记文件；
陪伴程序开着的话两秒内看到标记，把自己内存里的那份也清掉（不然它下次保存会把旧的写回去）。"""
from __future__ import annotations

import json
from pathlib import Path

FLAG = "clear_chat.flag"
CHAT_KEYS = ("facts", "last_session")


def clear_memory_data(data: dict) -> None:
    data["facts"] = []
    data.pop("last_session", None)


def clear_files(app_dir: Path) -> int:
    """清掉所有角色记忆文件里的聊天内容，并留标记给正在运行的陪伴程序。返回改了几个文件。"""
    n = 0
    for f in sorted(Path(app_dir).glob("memory_*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not any(data.get(k) for k in CHAT_KEYS):
            continue
        clear_memory_data(data)
        f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        n += 1
    (Path(app_dir) / FLAG).write_text("1", encoding="utf-8")
    return n


def take_flag(app_dir: Path) -> bool:
    """陪伴程序轮询：有清空请求就返回 True 并删掉标记。"""
    f = Path(app_dir) / FLAG
    if not f.exists():
        return False
    try:
        f.unlink()
    except OSError:
        pass
    return True

"""Read and edit the installed duck persona (identity, personality prompts, and sliders)."""

from dataclasses import fields as dataclass_fields
import json
import math
import os
import re
import tempfile
from pathlib import Path

import persona

PATH = Path(os.environ.get("DUCK_PERSONA") or persona.USER_PATH).expanduser()

TEXT_FIELDS = (
    ("description", "一句话简介", 600),
    ("character", "性格提示词", 4000),
    ("chat_character", "聊天风格提示词", 4000),
    ("express_style", "表达习惯", 3000),
    ("agent_style", "Agent 行动偏好", 2000),
)
SLIDER_FIELDS = (
    ("lively", "活泼度"),
    ("talkative", "爱说话程度"),
)


def _known_keys():
    return {f.name for f in dataclass_fields(persona.Persona)}


def _phrase(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label}须为文字")
    value = value.strip()
    if not 1 <= len(value) <= 24 or not any(ch.isalnum() for ch in value) or any(
        not ch.isalnum() and ch not in " -_·" for ch in value
    ):
        raise ValueError(f"{label}须为 1–24 个字，可用汉字、字母、数字、空格和连接符")
    return value


def _prompt_text(value, label, limit):
    if not isinstance(value, str):
        raise ValueError(f"{label}须为文字")
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(text) > limit:
        raise ValueError(f"{label}不能超过 {limit} 个字符")
    return text


def _slider(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label}须为 0 到 1 之间的数值")
    value = float(value)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{label}须在 0 到 1 之间")
    return round(value, 2)


def _rename_identity(value, prefixes, old_names, new_name):
    if isinstance(value, list):
        return [_rename_identity(item, prefixes, old_names, new_name) for item in value]
    if not isinstance(value, str):
        return value
    for prefix in prefixes:
        for old in old_names:
            identity = prefix + old
            if old and value.startswith(identity):
                return prefix + new_name + value[len(identity):]
    return value


def read():
    """Return the active persona's editable identity and personality fields."""
    current = persona.load()
    known = _known_keys()
    return {
        "name": current.name,
        "aliases": "、".join(current.name_aliases),
        "name_aliases": list(current.name_aliases),
        "pinyin": current.name_pinyin,
        "description": getattr(current, "description", ""),
        "character": getattr(current, "character", ""),
        "chat_character": getattr(current, "chat_character", ""),
        "express_style": getattr(current, "express_style", ""),
        "agent_style": getattr(current, "agent_style", "") if "agent_style" in known else "",
        "supports_agent_style": "agent_style" in known,
        "lively": round(float(getattr(current, "lively", 0.5)), 2),
        "talkative": round(float(getattr(current, "talkative", 0.5)), 2),
        "source": getattr(current, "source", ""),
    }


def save(data):
    current = persona.load()
    known = _known_keys()
    name = _phrase(data.get("name", current.name), "名字")

    raw_aliases = data.get("aliases", "、".join(current.name_aliases))
    if isinstance(raw_aliases, list):
        raw_aliases = "、".join(str(x) for x in raw_aliases)
    if not isinstance(raw_aliases, str):
        raise ValueError("唤醒别名须为文字")
    aliases = [_phrase(word, "唤醒别名") for word in re.split(r"[,，、\n]", raw_aliases) if word.strip()]
    aliases = list(dict.fromkeys(word for word in aliases if word != name))

    pinyin = data.get("pinyin", current.name_pinyin)
    if not isinstance(pinyin, str):
        raise ValueError("名字拼音须为文字")
    pinyin = " ".join(pinyin.lower().split())
    if pinyin and not re.fullmatch(r"[a-züv]+[1-5]( [a-züv]+[1-5])*", pinyin):
        raise ValueError("请给每个拼音标声调，用空格分隔。例如 xiao3 ya1")
    pinyin = pinyin.replace("ü", "v")

    # Resolve an existing symlink before writing so a persona managed by the owner stays linked.
    path = PATH.resolve()
    prior = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    desired = {**prior, "name": name, "name_aliases": aliases, "name_pinyin": pinyin}

    example = persona.load(persona.EXAMPLE)
    prefixes = ("你是", "我是", "你叫", "我叫", "你的名字是")

    if data.get("reset_prompts"):
        for key in ("description", "character", "chat_character", "express_style", "agent_style", "lively", "talkative"):
            desired.pop(key, None)
        if name != example.name:
            for key, starts in (("description", ("",)), ("character", prefixes), ("chat_character", prefixes)):
                value = getattr(example, key, "")
                changed = _rename_identity(value, starts, (example.name,), name)
                if changed != value:
                    desired[key] = changed
    else:
        manually_edited = set()
        for key, label, limit in TEXT_FIELDS:
            if key not in data or key not in known:
                continue
            text = _prompt_text(data[key], label, limit)
            prev_text = _prompt_text(getattr(current, key, ""), label, limit)
            if text != prev_text:
                manually_edited.add(key)
            if text or key == "agent_style":
                desired[key] = text
            else:
                desired.pop(key, None)

        for key, label in SLIDER_FIELDS:
            if key in data and key in known:
                desired[key] = _slider(data[key], label)

        if name != current.name:
            for key, starts in (("description", ("",)), ("character", prefixes), ("chat_character", prefixes)):
                if key in manually_edited:
                    continue
                value = desired.get(key, prior.get(key, getattr(current, key)))
                changed = _rename_identity(value, starts, (current.name, example.name), name)
                if changed != value:
                    desired[key] = changed

    if desired == prior:
        return name
    path.parent.mkdir(parents=True, exist_ok=True)
    candidate = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, encoding="utf-8", mode="w", delete=False) as stream:
            candidate = Path(stream.name)
            json.dump(desired, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        persona.load(str(candidate))
        candidate.replace(path)
    finally:
        if candidate:
            candidate.unlink(missing_ok=True)
    return name

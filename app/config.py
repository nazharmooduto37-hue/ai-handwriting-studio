# -*- coding: utf-8 -*-
"""Shared paths and catalog metadata for AI 手写工坊."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"
FONTS_DIR = ROOT / "fonts"
MODELS_DIR = ROOT / "models"
LOCAL_GGUF = MODELS_DIR / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
LLAMA_DIR = ROOT / "tools" / "llama"
LLAMA_SERVER_EXE = LLAMA_DIR / "llama-server.exe"
LOCAL_MODEL_NAME = "Qwen2.5-1.5B"
LOCAL_MODEL_LABEL = "本地 Qwen2.5-1.5B（Q4）"
LLAMA_PORT_START = 8790
OUTPUTS_DIR = ROOT / "outputs"
DATA_DIR = ROOT / "data"
LOGS_DIR = ROOT / "logs"
SETTINGS_FILE = DATA_DIR / "settings.json"

A4_W = 2480
A4_H = 3508
DPI = 300
APP_VERSION = "1.1.0"
APP_NAME = "AI 手写工坊"

WINDIR = Path(os.environ.get("WINDIR", r"C:\Windows"))

# All bundled fonts are open-source (SIL OFL 1.1). Windows fonts are used only
# when they already exist on this machine and are never redistributed.
FONT_DEFS = [
    {
        "id": "yozai",
        "name": "悠哉手写",
        "desc": "自然随性 · 清秀",
        "file": FONTS_DIR / "Yozai-Regular.ttf",
        "sample": "手写",
        "license": "SIL OFL 1.1",
    },
    {
        "id": "wenkai",
        "name": "文楷手写",
        "desc": "端正清秀 · 耐看",
        "file": FONTS_DIR / "LXGWWenKai-Regular.ttf",
        "sample": "手写",
        "license": "SIL OFL 1.1",
    },
    {
        "id": "xiaolai",
        "name": "小赖手写",
        "desc": "圆润轻松 · 可爱",
        "file": FONTS_DIR / "Xiaolai-Regular.ttf",
        "sample": "手写",
        "license": "SIL OFL 1.1",
    },
    {
        "id": "kai",
        "name": "楷体",
        "desc": "工整规范 · 考卷感",
        "file": WINDIR / "Fonts" / "simkai.ttf",
        "sample": "手写",
        "license": "Windows 系统字体（本机使用）",
    },
    {
        "id": "fangsong",
        "name": "仿宋",
        "desc": "清瘦利落 · 正式",
        "file": WINDIR / "Fonts" / "simfang.ttf",
        "sample": "手写",
        "license": "Windows 系统字体（本机使用）",
    },
]

PAPER_DEFS = [
    {"id": "white", "name": "纯白纸", "desc": "真实纸纹"},
    {"id": "lined", "name": "横线信纸", "desc": "经典蓝线"},
    {"id": "grid", "name": "方格稿纸", "desc": "一格一字"},
    {"id": "dotted", "name": "点阵纸", "desc": "轻盈手账"},
    {"id": "kraft", "name": "牛皮纸", "desc": "复古温暖"},
]

PRESENTATION_DEFS = [
    {"id": "photo", "name": "桌面实拍", "desc": "木桌上的纸张 · 自然光影与角度"},
    {"id": "scan", "name": "扫描纸面", "desc": "边缘到边缘的真实纸张质感 · 适合打印"},
]

INK_OPTIONS = [
    {"id": "navy", "name": "蓝黑", "hex": "#1f2d4d"},
    {"id": "black", "name": "墨黑", "hex": "#171717"},
    {"id": "blue", "name": "钢蓝", "hex": "#23427a"},
    {"id": "green", "name": "墨绿", "hex": "#1f3d31"},
    {"id": "brown", "name": "深棕", "hex": "#4a3328"},
]

LENGTH_OPTIONS = {
    "short": {"label": "短篇", "chars": 260, "hint": "约 260 字"},
    "medium": {"label": "中篇", "chars": 480, "hint": "约 480 字"},
    "long": {"label": "长篇", "chars": 720, "hint": "约 720 字"},
    "xlong": {"label": "超长", "chars": 1000, "hint": "约 1000 字"},
}

TONE_OPTIONS = [
    "自然真诚",
    "细腻抒情",
    "朴实平易",
    "正式庄重",
    "活泼轻快",
    "议论有力",
]

GENRE_CHIPS = [
    {
        "id": "essay",
        "label": "散文",
        "prompt": "以《秋天的傍晚》为题，写一篇记叙散文，从一件生活小事写起，写出自己的感受。",
    },
    {
        "id": "letter",
        "label": "书信",
        "prompt": "给许久未见的老朋友写一封信，回忆一件共同经历的往事，表达思念与祝福。",
    },
    {
        "id": "review",
        "label": "读后感",
        "prompt": "写一篇《平凡的世界》读后感，结合书中一个人物和自己的生活体验，谈对坚持与成长的理解。",
    },
    {
        "id": "speech",
        "label": "演讲稿",
        "prompt": "以“把小事做好”为主题，写一篇面向中学生的演讲稿，观点鲜明，有两个具体事例。",
    },
    {
        "id": "report",
        "label": "工作总结",
        "prompt": "写一份学期学习总结，回顾这学期的收获与不足，提出下学期的三个具体改进计划。",
    },
    {
        "id": "reflection",
        "label": "检讨书",
        "prompt": "因为上课迟到写一份检讨书，态度诚恳，分析原因，提出具体改正措施。",
    },
]

EXTERNAL_PRESETS = {
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "key_hint": "sk-...",
        "note": "按量计费，中文写作质量高，适合对文笔要求更高的场景。",
    },
    "siliconflow": {
        "name": "硅基流动",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "key_hint": "sk-...",
        "note": "OpenAI 兼容接口，可选平台上的通义千问、DeepSeek 等模型。",
    },
    "ollama": {
        "name": "本机 Ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen3:4b",
        "key_hint": "可留空",
        "note": "如果你已安装 Ollama，可直接调用本机其他模型；无需 API Key。",
    },
}

DEFAULT_SETTINGS = {
    "engine": "local",
    "base_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
}

# -*- coding: utf-8 -*-
"""Local llama.cpp writer + optional OpenAI-compatible API."""
from __future__ import annotations

import atexit
import errno
import json
import logging
import os
import re
import socket
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from config import (
    DEFAULT_SETTINGS,
    LENGTH_OPTIONS,
    LLAMA_PORT_START,
    LLAMA_SERVER_EXE,
    LOCAL_GGUF,
    LOCAL_MODEL_LABEL,
    LOCAL_MODEL_NAME,
    LOGS_DIR,
    SETTINGS_FILE,
)

log = logging.getLogger("ai_handwriting.ai")


class AIError(RuntimeError):
    """A user-facing AI generation problem."""


def load_settings() -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    try:
        if SETTINGS_FILE.is_file():
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in DEFAULT_SETTINGS:
                    if key in data and isinstance(data[key], str):
                        settings[key] = data[key]
    except Exception:
        log.exception("Failed to read settings")
    return settings


def save_settings(data: dict[str, Any]) -> dict[str, Any]:
    settings = load_settings()
    for key in ("engine", "base_url", "api_key", "model"):
        if key in data and isinstance(data[key], str):
            settings[key] = data[key].strip()
    if settings["engine"] not in ("local", "external"):
        settings["engine"] = "local"
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    return settings


def _paragraph_hint(chars: int) -> str:
    if chars <= 300:
        return "只写 3 个自然段，每段约 85 字"
    if chars <= 520:
        return "写 4 到 5 个自然段，每段约 100 字"
    if chars <= 760:
        return "写 5 到 6 个自然段，每段约 120 字"
    return "写 6 到 8 个自然段，每段约 130 字"


def build_messages(payload: dict[str, Any]) -> tuple[list[dict[str, str]], int, float]:
    mode = str(payload.get("mode") or "write")
    prompt = str(payload.get("prompt") or "").strip()
    source = str(payload.get("text") or "").strip()
    tone = str(payload.get("tone") or "自然真诚").strip() or "自然真诚"
    length = str(payload.get("length") or "medium")
    length_info = LENGTH_OPTIONS.get(length, LENGTH_OPTIONS["medium"])
    chars = int(length_info["chars"])
    paragraphs = _paragraph_hint(chars)
    original_len = len(re.sub(r"\s", "", source))

    system = (
        "你是一名擅长中文写作的助手。你的文字朴素、具体、真诚、通顺，像真人写下的亲身经历；"
        "少用比喻、排比和华丽形容词，不说空话套话，不用网络流行语，不写题记，不喊口号，"
        "不编造名人名言、数据、新闻或不熟悉的生活细节；不要使用[你的名字]、[日期]这类占位符。"
        "只输出文章正文，不要标题，不要字数统计，不要写作说明，不要 Markdown 标题或加粗。"
        "段落之间空一行。直接开始正文。"
    )

    if mode == "polish":
        if not source:
            raise AIError("请先输入需要润色的文字。")
        max_chars = max(260, min(2200, int(original_len * 1.25 + 100)))
        user = (
            "请润色下面这段文字：保持原意、原有人称和基本篇幅，改掉不通顺和重复的句子，"
            "让表达更自然、更有画面感，补全明显的错别字。只输出润色后的正文，不要标题，不要解释。\n\n"
            f"原文：\n{source[:6000]}"
        )
        return (
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            int(max_chars * 0.75) + 40,
            0.55,
        )

    if mode == "expand":
        if not source:
            raise AIError("请先输入需要扩写的文字。")
        target = max(chars, int(original_len * 1.6), original_len + 120)
        target = min(2200, target)
        user = (
            f"请把下面这段文字扩写到约 {target} 字。保留原意、主要情节和语气，"
            "补充具体的细节、动作、环境和心理感受，不要重复堆砌，不要跑题。"
            "只输出扩写后的正文，不要标题，不要解释。\n\n"
            f"原文：\n{source[:5000]}"
        )
        return (
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            min(1500, int(target * 0.75) + 50),
            0.68,
        )

    # default: fresh writing
    if not prompt:
        raise AIError("请先写下题目或写作要求。")
    max_chars = int(chars * 1.25)
    user = (
        f"请根据下面的要求写一篇文章。\n"
        f"题目与要求：{prompt}\n"
        f"篇幅：全文约 {chars} 字（含标点），不要超过 {max_chars} 字；{paragraphs}。"
        "写够意思就收尾，不要为凑字数重复或扩写。\n"
        f"文风：{tone}。\n"
        "写法：围绕一个明确的中心，写一件具体的小事，用动作、对话和当时的感受把事情写清楚，"
        "少讲大道理；开头自然入题，结尾简洁收束；段落之间空一行。\n"
        "只输出正文，不要写“标题：”“正文：”等字样，不要标题、序号、字数说明或任何解释。"
    )
    # Qwen's Chinese tokenizer averages ~0.62 tokens per character. A tight
    # cap keeps "short" actually short; the post-processor trims any trailing
    # half sentence at a natural punctuation boundary.
    max_new_tokens = min(1400, int(chars * 0.68) + 30)
    return (
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_new_tokens,
        0.65,
    )


_TITLE_PATTERNS = [
    re.compile(r"^\s*标题\s*[：:]\s*[《“\"]?(.+?)[》”\"]?\s*$"),
    re.compile(r"^\s*题目\s*[：:]\s*[《“\"]?(.+?)[》”\"]?\s*$"),
]


_SENTENCE_ENDS = "。！？!?…"
_SOFT_TAILS = "”\"』」）)】"


def fit_article_length(body: str, target_chars: int) -> str:
    """Trim an over-long or abruptly cut article at a natural sentence end."""
    body = body.strip()
    limit = int(target_chars * 1.32)
    if not body:
        return body

    def cut_at_sentence(text: str, hard_limit: int) -> str:
        chunk = text[:hard_limit]
        best = -1
        for ch in _SENTENCE_ENDS:
            best = max(best, chunk.rfind(ch))
        if best >= int(hard_limit * 0.55):
            end = best + 1
            while end < len(chunk) and chunk[end] in _SOFT_TAILS + " \n":
                end += 1
            return chunk[:end].rstrip()
        return chunk.rstrip("，、；：,;: \n") + "……"

    tail = body[-1:] if body else ""
    ends_well = tail in _SENTENCE_ENDS or (tail in _SOFT_TAILS and len(body) > 1 and body[-2] in _SENTENCE_ENDS)
    if len(body) > limit or not ends_well:
        hard_limit = limit if len(body) > limit else len(body)
        body = cut_at_sentence(body, hard_limit)
    return re.sub(r"\n{3,}", "\n\n", body).strip()


def clean_ai_text(raw: str, *, expect_title: bool = True) -> tuple[str, str]:
    """Return (clean_body, extracted_title)."""
    text = (raw or "").strip()
    if not text:
        return "", ""

    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S | re.I)
    text = re.sub(r"</?think>", "", text, flags=re.I)
    text = text.strip()

    # Strip a fenced block if a model wrapped its answer.
    fenced = re.search(r"```(?:text|markdown|md)?\s*\n(.*?)```", text, flags=re.S)
    if fenced and len(fenced.group(1).strip()) > 20:
        text = fenced.group(1).strip()

    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)

    title = ""
    if expect_title and lines:
        first = lines[0].strip()
        matched = False
        for pattern in _TITLE_PATTERNS:
            m = pattern.match(first)
            if m:
                title = m.group(1).strip().strip("《》【】[]\"“”")
                lines.pop(0)
                matched = True
                break
        if not matched and re.fullmatch(r"[《【\[][^《》【】\[\]]{1,30}[》】\]]", first):
            title = first[1:-1].strip()
            lines.pop(0)
        if not matched and first in ("正文", "正文：", "正文:"):
            lines.pop(0)
        if not matched and 2 <= len(first) <= 18 and not re.search(r"[，。！？；：,.!?;:]", first):
            # Small models often ignore "no title" and put a bare title on the
            # first line, followed by a blank line and the body.
            rest_lines = lines[1:]
            rest_text = "\n".join(rest_lines).strip()
            blank_after = bool(rest_lines) and not rest_lines[0].strip()
            if (blank_after or re.match(r"^[\s　]", rest_lines[0] if rest_lines else "")) and len(rest_text) > 80:
                title = first
                lines = rest_lines
                while lines and not lines[0].strip():
                    lines.pop(0)

    cleaned_lines: list[str] = []
    for line in lines:
        line = line.strip()
        if not line:
            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            continue
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = line.replace("**", "").replace("__", "")
        line = re.sub(r"^(正文|文章正文)\s*[：:]\s*", "", line)
        line = re.sub(r"^[（(]?约?\s*\d{3,4}\s*字[）)]?$", "", line)
        if line:
            cleaned_lines.append(line)
    while cleaned_lines and cleaned_lines[-1] == "":
        cleaned_lines.pop()

    body = "\n".join(cleaned_lines).strip()
    body = re.sub(r"\n{3,}", "\n\n", body)
    if title:
        body = re.sub(r"^[《“\"]?" + re.escape(title) + r"[》”\"]?\s*\n+", "", body)
    return body, title


@dataclass
class LocalState:
    loaded: bool = False
    loading: bool = False
    error: str = ""


class LocalLlamaWriter:
    """Runs llama-server.exe (llama.cpp) on localhost and talks to its API."""

    def __init__(self) -> None:
        self.exe = LLAMA_SERVER_EXE
        self.model_path = LOCAL_GGUF
        self.proc: subprocess.Popen | None = None
        self.port: int | None = None
        self._lock = threading.Lock()
        self._start_lock = threading.Lock()
        self._log_path = LOGS_DIR / "llama-server.log"
        self.state = LocalState()

    @property
    def available(self) -> bool:
        return self.exe.is_file() and self.model_path.is_file()

    def _health(self, port: int | None = None) -> bool:
        port = port or self.port
        if not port:
            return False
        try:
            import requests

            response = requests.get(f"http://127.0.0.1:{port}/health", timeout=1.2)
            return response.status_code == 200
        except Exception:
            return False

    def _free_port(self) -> int:
        import select

        for port in range(LLAMA_PORT_START, LLAMA_PORT_START + 30):
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.setblocking(False)
                result = sock.connect_ex(("127.0.0.1", port))
                busy = result == 0
                if not busy and result in (errno.ENOTCONN, 10035, 10036, 115):
                    _, writable, _ = select.select([], [sock], [], 0.1)
                    busy = bool(writable) and sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0
                if not busy:
                    return port
            finally:
                sock.close()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    def _tail_log(self, limit: int = 800) -> str:
        try:
            data = self._log_path.read_bytes()[-limit * 2 :]
            return data.decode("utf-8", errors="replace")[-limit:]
        except Exception:
            return ""

    def _ensure_server(self) -> None:
        if self.proc is not None and self.proc.poll() is None and self._health():
            return
        with self._start_lock:
            if self.proc is not None and self.proc.poll() is None and self._health():
                return
            if not self.exe.is_file() or not self.model_path.is_file():
                missing = self.exe if not self.exe.is_file() else self.model_path
                raise AIError(f"本地 AI 运行文件缺失（{missing.name}），请在“AI 引擎”中改用外部接口。")
            self.state.loading = True
            self.state.error = ""
            port: int | None = None
            try:
                LOGS_DIR.mkdir(parents=True, exist_ok=True)
                self._log_path.write_bytes(b"")
                port = self._free_port()
                # Ryzen 7 5800H benchmark: 8 threads (physical cores) is the
                # sweet spot; 12+ threads were ~25% slower on this CPU.
                threads = max(4, min(8, (os.cpu_count() or 8) // 2))
                args = [
                    str(self.exe),
                    "-m",
                    str(self.model_path),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "-c",
                    "4096",
                    "-t",
                    str(threads),
                    "--parallel",
                    "1",
                    "--jinja",
                    "--alias",
                    "qwen-local",
                ]
                creationflags = 0
                if os.name == "nt":
                    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                log_file = open(self._log_path, "ab", buffering=0)
                try:
                    self.proc = subprocess.Popen(
                        args,
                        cwd=str(self.exe.parent),
                        stdin=subprocess.DEVNULL,
                        stdout=log_file,
                        stderr=subprocess.STDOUT,
                        creationflags=creationflags,
                    )
                finally:
                    log_file.close()
                self.port = port
                log.info("Starting llama-server: %s", " ".join(args))
                deadline = time.time() + 120
                while time.time() < deadline:
                    if self.proc.poll() is not None:
                        raise AIError("本地 AI 服务启动失败：" + (self._tail_log(280) or "未知原因"))
                    if self._health(port):
                        self.state.loaded = True
                        log.info("llama-server ready on port %s", port)
                        return
                    time.sleep(0.35)
                raise AIError("本地 AI 服务启动超时，请重试；如果反复出现，请查看 logs/llama-server.log。")
            except AIError:
                self.state.error = "本地 AI 服务启动失败"
                self._terminate_proc()
                raise
            except Exception as exc:
                self.state.error = str(exc)
                self._terminate_proc()
                log.exception("Failed to start llama-server")
                raise AIError(f"本地 AI 服务启动失败：{exc}") from exc
            finally:
                self.state.loading = False

    def _terminate_proc(self) -> None:
        proc = self.proc
        self.proc = None
        self.port = None
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=6)
                except Exception:
                    proc.kill()
        except Exception:
            log.exception("Failed to stop llama-server")

    def stop(self) -> None:
        self._terminate_proc()
        self.state.loaded = False

    def preload_async(self) -> None:
        if not self.available or self.state.loaded or self.state.loading:
            return
        threading.Thread(target=self._safe_preload, name="local-model-preload", daemon=True).start()

    def _safe_preload(self) -> None:
        try:
            self._ensure_server()
        except Exception:
            log.exception("Local model preload failed")

    def generate(self, messages: list[dict[str, str]], max_new_tokens: int, temperature: float) -> tuple[str, float]:
        if not self.available:
            raise AIError("没有找到本地模型文件，请在“AI 引擎”中改用外部 API。")
        import requests

        self._ensure_server()
        payload = {
            "model": "qwen-local",
            "messages": messages,
            "temperature": max(0.2, min(1.2, temperature)),
            "top_p": 0.84,
            "top_k": 28,
            "repeat_penalty": 1.08,
            "max_tokens": max(64, min(3000, int(max_new_tokens))),
            "stream": False,
            "cache_prompt": False,
        }
        t0 = time.perf_counter()
        with self._lock:
            try:
                response = requests.post(
                    f"http://127.0.0.1:{self.port}/v1/chat/completions",
                    json=payload,
                    timeout=(10, 420),
                )
            except requests.exceptions.Timeout as exc:
                raise AIError("本地 AI 写稿超时，可以把篇幅调短一些再试。") from exc
            except requests.exceptions.RequestException as exc:
                raise AIError(f"连接本地 AI 服务没有成功：{exc}") from exc
        if response.status_code >= 400:
            detail = self._tail_log(240)
            raise AIError(f"本地 AI 返回错误（{response.status_code}）：{detail or response.text[:200]}")
        try:
            data = response.json()
            message = data["choices"][0]["message"]
            text = message.get("content") or ""
            if not text and message.get("reasoning_content"):
                text = message["reasoning_content"]
        except Exception as exc:
            raise AIError("本地 AI 返回了无法解析的内容。") from exc
        return str(text), time.perf_counter() - t0


local_writer = LocalLlamaWriter()
atexit.register(local_writer.stop)


def call_external(messages: list[dict[str, str]], settings: dict[str, Any], max_tokens: int, temperature: float) -> tuple[str, float]:
    import requests

    base_url = (settings.get("base_url") or "").strip().rstrip("/")
    model = (settings.get("model") or "").strip()
    api_key = (settings.get("api_key") or "").strip()
    if not base_url:
        raise AIError("请先在“AI 引擎”中填写 API 地址。")
    if not model:
        raise AIError("请先在“AI 引擎”中填写模型名称。")
    is_local_endpoint = any(token in base_url for token in ("127.0.0.1", "localhost", "0.0.0.0"))
    if not api_key and not is_local_endpoint:
        raise AIError("请先在“AI 引擎”中填写 API Key，或把引擎切换回免费的本地模型。")

    url = base_url + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": max(0.1, min(1.3, temperature)),
        "max_tokens": max(64, min(4000, int(max_tokens))),
        "stream": False,
    }
    t0 = time.perf_counter()
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=(12, 180))
    except requests.exceptions.Timeout as exc:
        raise AIError("外部 AI 接口响应超时，请稍后重试或改用本地模型。") from exc
    except requests.exceptions.RequestException as exc:
        raise AIError(f"连接外部 AI 接口没有成功：{exc}") from exc

    if response.status_code >= 400:
        detail = ""
        try:
            data = response.json()
            detail = str(data.get("error", {}).get("message") or data.get("message") or data)[:240]
        except Exception:
            detail = response.text[:240]
        raise AIError(f"外部 AI 接口返回错误（{response.status_code}）：{detail}")

    try:
        data = response.json()
        text = data["choices"][0]["message"]["content"]
        if isinstance(text, list):
            text = "".join(str(part.get("text", "")) for part in text if isinstance(part, dict))
    except Exception as exc:
        raise AIError("外部 AI 接口返回了无法解析的内容。") from exc
    return str(text or ""), time.perf_counter() - t0


def generate_article(payload: dict[str, Any], settings: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = settings or load_settings()
    messages, max_tokens, temperature = build_messages(payload)
    mode = str(payload.get("mode") or "write")
    expect_title = mode == "write"

    if settings.get("engine") == "external":
        raw_text, elapsed = call_external(messages, settings, max_tokens, temperature)
        engine_label = settings.get("model") or "外部 API"
        engine_id = "external"
    else:
        raw_text, elapsed = local_writer.generate(messages, max_tokens, temperature)
        engine_label = LOCAL_MODEL_LABEL
        engine_id = "local"

    body, title = clean_ai_text(raw_text, expect_title=expect_title)
    if len(body) < 12:
        raise AIError("AI 这次没有写出足够的内容，请换一种说法再试一次。")
    if mode == "write":
        length_key = str(payload.get("length") or "medium")
        target_chars = int(LENGTH_OPTIONS.get(length_key, LENGTH_OPTIONS["medium"])["chars"])
        body = fit_article_length(body, target_chars)
    if mode != "write":
        title = ""
    return {
        "text": body,
        "title": title,
        "char_count": len(re.sub(r"\s", "", body)),
        "engine": engine_id,
        "engine_label": engine_label,
        "elapsed": round(elapsed, 1),
        "mode": mode,
    }

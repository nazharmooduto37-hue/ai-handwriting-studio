# -*- coding: utf-8 -*-
"""AI 手写工坊 — local web application entry point."""
from __future__ import annotations

import argparse
import errno
import http.client
import io
import json
import logging
import os
import select
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
import zipfile
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_file, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from config import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    DATA_DIR,
    EXTERNAL_PRESETS,
    FONT_DEFS,
    FONT_WORKSHOP_CHARS,
    GENRE_CHIPS,
    INK_OPTIONS,
    LENGTH_OPTIONS,
    LOCAL_MODEL_NAME,
    LOGS_DIR,
    OUTPUTS_DIR,
    PAPER_DEFS,
    PRESENTATION_DEFS,
    ROOT,
    STATIC_DIR,
    TONE_OPTIONS,
)
from ai_writer import AIError, generate_article, load_settings, local_writer, save_settings
from document_ingest import IngestError, ingest_document
from font_store import (
    AssetError,
    delete_custom_font,
    delete_custom_paper,
    delete_personal_font,
    list_custom_papers,
    save_custom_font,
    save_custom_paper,
    save_personal_font,
)
from handwriting_engine import (
    RenderError,
    available_fonts,
    list_outputs,
    load_output,
    make_font_samples,
    make_paper_thumbnails,
    render_handwriting,
)

APP_ID = "ai-handwriting-studio"
DEFAULT_PORT = 8765
IDLE_TIMEOUT_SECONDS = 3 * 3600

_last_activity = time.time()
_render_lock = threading.Lock()
_server_holder: dict[str, object] = {}


def setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    if getattr(root_logger, "_ai_handwriting_configured", False):
        return
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    file_handler = RotatingFileHandler(
        LOGS_DIR / "app.log", maxBytes=1_500_000, backupCount=2, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root_logger.addHandler(file_handler)
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(fmt)
        root_logger.addHandler(stream_handler)
    root_logger._ai_handwriting_configured = True  # type: ignore[attr-defined]


def create_app() -> Flask:
    setup_logging()
    app = Flask(__name__, template_folder=str(ROOT / "app" / "templates"), static_folder=str(STATIC_DIR))
    app.config["JSON_AS_ASCII"] = False
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024
    log = logging.getLogger("ai_handwriting.web")

    @app.errorhandler(RequestEntityTooLarge)
    def _too_large(_exc):
        return jsonify(ok=False, error="上传的文件超过 32 MB，请压缩或拆分后再试。"), 413

    try:
        make_font_samples(STATIC_DIR)
        make_paper_thumbnails(STATIC_DIR)
    except Exception:
        log.exception("Static sample generation failed")

    @app.before_request
    def _touch_activity() -> None:
        global _last_activity
        _last_activity = time.time()

    @app.after_request
    def _no_cache_api(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def index():
        return render_template("index.html", app_version=APP_VERSION)

    @app.get("/api/ping")
    def ping():
        return jsonify(ok=True, app=APP_ID, version=APP_VERSION)

    def papers_payload() -> list[dict[str, object]]:
        out: list[dict[str, object]] = []
        for item in PAPER_DEFS:
            out.append({**item, "kind": "builtin", "thumb_url": f"/static/paper-thumbs/{item['id']}.jpg"})
        try:
            for item in list_custom_papers():
                out.append({**item, "kind": "custom", "thumb_url": f"/static/paper-thumbs/{item['id']}.jpg"})
        except Exception:
            pass
        return out

    @app.get("/api/status")
    def status():
        settings = load_settings()
        fonts = available_fonts()
        return jsonify(
            ok=True,
            app=APP_ID,
            version=APP_VERSION,
            tagline=APP_TAGLINE,
            fonts=fonts,
            papers=papers_payload(),
            presentations=PRESENTATION_DEFS,
            inks=INK_OPTIONS,
            lengths=[{"id": key, **value} for key, value in LENGTH_OPTIONS.items()],
            tones=TONE_OPTIONS,
            chips=GENRE_CHIPS,
            presets=EXTERNAL_PRESETS,
            settings=settings,
            local_ai={
                "available": local_writer.available,
                "loaded": local_writer.state.loaded,
                "loading": local_writer.state.loading,
                "error": local_writer.state.error,
                "model": LOCAL_MODEL_NAME,
            },
            font_workshop_chars=FONT_WORKSHOP_CHARS,
            max_upload_bytes=32 * 1024 * 1024,
            outputs_dir=str(OUTPUTS_DIR),
            root=str(ROOT),
        )

    @app.post("/api/extract")
    def extract_document():
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify(ok=False, error="请选择一个 Word、PDF、图片或文本文件。"), 400
        try:
            data = upload.read()
            result = ingest_document(upload.filename, data)
            return jsonify(**result)
        except IngestError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("Document extraction failed")
            return jsonify(ok=False, error=f"读取文档时出现异常：{exc}"), 500

    @app.post("/api/upload_font")
    def upload_font():
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify(ok=False, error="请选择一个 .ttf 或 .otf 字体文件。"), 400
        try:
            font = save_custom_font(upload.filename, upload.read())
            return jsonify(
                ok=True,
                font={**{k: v for k, v in font.items() if k != "file"}, "sample_url": f"/static/font-samples/{font['id']}.png"},
                fonts=available_fonts(),
            )
        except AssetError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("Font upload failed")
            return jsonify(ok=False, error=f"上传字体时出现异常：{exc}"), 500

    @app.post("/api/upload_paper")
    def upload_paper():
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return jsonify(ok=False, error="请选择一张纸张背景图片。"), 400
        try:
            paper = save_custom_paper(upload.filename, upload.read(), str(request.form.get("name") or ""))
            return jsonify(
                ok=True,
                paper={**{k: v for k, v in paper.items() if k != "file"}, "thumb_url": f"/static/paper-thumbs/{paper['id']}.jpg"},
                papers=papers_payload(),
            )
        except AssetError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("Paper upload failed")
            return jsonify(ok=False, error=f"上传纸张背景时出现异常：{exc}"), 500

    @app.post("/api/personal_font")
    def create_personal_font():
        payload = request.get_json(silent=True) or {}
        try:
            font = save_personal_font(payload)
            return jsonify(
                ok=True,
                font={
                    **{k: v for k, v in font.items() if k != "file"},
                    "sample_url": f"/static/font-samples/{font['id']}.png",
                },
                fonts=available_fonts(),
            )
        except AssetError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("Personal font creation failed")
            return jsonify(ok=False, error=f"生成个人字体时出现异常：{exc}"), 500

    @app.post("/api/delete_font/<font_id>")
    def remove_font(font_id: str):
        removed = False
        if font_id.startswith("personal-"):
            removed = delete_personal_font(font_id)
        elif font_id.startswith("custom-"):
            removed = delete_custom_font(font_id)
        if not removed:
            return jsonify(ok=False, error="没有找到这个自定义字体。"), 404
        return jsonify(ok=True, fonts=available_fonts())

    @app.post("/api/delete_paper/<paper_id>")
    def remove_paper(paper_id: str):
        if not delete_custom_paper(paper_id):
            return jsonify(ok=False, error="没有找到这个自定义纸张。"), 404
        return jsonify(ok=True, papers=papers_payload())

    @app.post("/api/ai")
    def ai_generate():
        payload = request.get_json(silent=True) or {}
        try:
            result = generate_article(payload)
            return jsonify(ok=True, **result)
        except AIError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("AI generation failed")
            return jsonify(ok=False, error=f"AI 写稿时出现异常：{exc}"), 500

    @app.post("/api/render")
    def render():
        payload = request.get_json(silent=True) or {}
        try:
            with _render_lock:
                meta = render_handwriting(
                    text=str(payload.get("text") or ""),
                    title=str(payload.get("title") or ""),
                    signature=str(payload.get("signature") or ""),
                    font_id=str(payload.get("font_id") or "yozai"),
                    paper_id=str(payload.get("paper_id") or "lined"),
                    ink_hex=str(payload.get("ink_hex") or "#1f2d4d"),
                    neatness=payload.get("neatness", 76),
                    font_size=payload.get("font_size", 86),
                    line_spacing=payload.get("line_spacing", 116),
                    show_page_numbers=bool(payload.get("show_page_numbers", True)),
                    indent=bool(payload.get("indent", True)),
                    presentation=str(payload.get("presentation") or "photo"),
                    position_messiness=payload.get("position_messiness"),
                    stroke_messiness=payload.get("stroke_messiness"),
                    correction_rate=payload.get("correction_rate", 0),
                    typo_rate=payload.get("typo_rate", 0),
                    word_spacing=payload.get("word_spacing"),
                    dpi=payload.get("dpi", 300),
                    seed=payload.get("seed"),
                )
            return jsonify(ok=True, **meta)
        except RenderError as exc:
            return jsonify(ok=False, error=str(exc)), 400
        except Exception as exc:
            log.exception("Render failed")
            return jsonify(ok=False, error=f"生成手写稿时出现异常：{exc}"), 500

    @app.get("/api/history")
    def history():
        items = []
        for meta in list_outputs(14):
            items.append(
                {
                    "id": meta.get("id"),
                    "title": meta.get("title") or "未命名手写稿",
                    "page_count": meta.get("page_count", 1),
                    "char_count": meta.get("char_count", 0),
                    "created_at": meta.get("created_at", ""),
                    "preview": meta.get("preview", ""),
                    "font_name": meta.get("font_name", ""),
                    "paper_name": meta.get("paper_name", ""),
                    "presentation": meta.get("presentation", "scan"),
                    "presentation_name": meta.get("presentation_name", "扫描纸面"),
                }
            )
        return jsonify(ok=True, items=items)

    @app.get("/api/output/<out_id>")
    def output_meta(out_id: str):
        meta = load_output(out_id)
        if not meta:
            return jsonify(ok=False, error="这条记录已经不存在。"), 404
        meta = dict(meta)
        meta["pdf_url"] = f"/outputs/{out_id}/{meta['pdf_name']}"
        return jsonify(ok=True, **meta)

    @app.get("/api/zip/<out_id>")
    def zip_output(out_id: str):
        meta = load_output(out_id)
        if not meta:
            return jsonify(ok=False, error="这条记录已经不存在。"), 404
        out_dir = OUTPUTS_DIR / out_id
        buffer = io.BytesIO()
        seen: set[str] = set()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for page in meta.get("pages", []):
                for key in ("png", "photo"):
                    file_name = Path(str(page.get(key, ""))).name
                    if not file_name:
                        continue
                    target = out_dir / file_name
                    if target.is_file() and file_name not in seen:
                        archive.write(target, arcname=file_name)
                        seen.add(file_name)
            pdf_file = out_dir / str(meta.get("pdf_name") or "手写稿.pdf")
            if pdf_file.is_file():
                archive.write(pdf_file, arcname=pdf_file.name)
            archive.writestr(
                "说明.txt",
                "AI 手写工坊导出\r\n"
                f"标题：{meta.get('title') or '未命名'}\r\n"
                f"页数：{meta.get('page_count', 1)}\r\n"
                f"字数：{meta.get('char_count', 0)}\r\n"
                f"字迹：{meta.get('font_name', '')}\r\n"
                f"纸张：{meta.get('paper_name', '')}\r\n"
                f"生成时间：{meta.get('created_at', '')}\r\n",
            )
        buffer.seek(0)
        download_name = f"{meta.get('download_stem') or '手写稿'}_图片包.zip"
        return send_file(buffer, mimetype="application/zip", as_attachment=True, download_name=download_name)

    @app.get("/api/settings")
    def get_settings():
        return jsonify(ok=True, settings=load_settings())

    @app.post("/api/settings")
    def set_settings():
        payload = request.get_json(silent=True) or {}
        settings = save_settings(payload)
        return jsonify(ok=True, settings=settings)

    @app.post("/api/open_outputs")
    def open_outputs():
        try:
            OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(OUTPUTS_DIR))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(OUTPUTS_DIR)])
            else:
                subprocess.Popen(["xdg-open", str(OUTPUTS_DIR)])
            return jsonify(ok=True)
        except Exception as exc:
            return jsonify(ok=False, error=f"打开输出文件夹没有成功：{exc}"), 500

    @app.post("/api/open_path")
    def open_path():
        payload = request.get_json(silent=True) or {}
        target = str(payload.get("path") or "outputs")
        base = (ROOT / target).resolve() if target in ("outputs", "fonts", "data", "logs") else OUTPUTS_DIR.resolve()
        if not base.exists():
            return jsonify(ok=False, error="文件夹尚未创建。"), 404
        try:
            if os.name == "nt":
                os.startfile(str(base))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(base)])
            else:
                subprocess.Popen(["xdg-open", str(base)])
            return jsonify(ok=True)
        except Exception as exc:
            return jsonify(ok=False, error=str(exc)), 500

    @app.post("/api/delete/<out_id>")
    def delete_output(out_id: str):
        if load_output(out_id) is None:
            return jsonify(ok=False, error="这条记录已经不存在。"), 404
        try:
            shutil.rmtree(OUTPUTS_DIR / out_id)
            return jsonify(ok=True)
        except Exception as exc:
            return jsonify(ok=False, error=f"删除没有成功：{exc}"), 500

    @app.route("/outputs/<path:filename>")
    def outputs(filename: str):
        return send_from_directory(OUTPUTS_DIR, filename, conditional=True)

    @app.route("/favicon.ico")
    def favicon():
        candidate = STATIC_DIR / "favicon.ico"
        if candidate.exists():
            return send_from_directory(STATIC_DIR, "favicon.ico")
        return ("", 204)

    @app.post("/api/shutdown")
    def shutdown():
        holder = _server_holder
        server = holder.get("server")

        def _stop():
            time.sleep(0.4)
            try:
                local_writer.stop()
            except Exception:
                log.exception("Local AI shutdown failed")
            try:
                if server is not None:
                    server.shutdown()  # type: ignore[attr-defined]
            except Exception:
                log.exception("Server shutdown failed")

        threading.Thread(target=_stop, daemon=True).start()
        return jsonify(ok=True)

    return app


def _port_in_use(port: int) -> bool:
    """Non-blocking loopback probe (blocking probes cost ~0.4s per closed port)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setblocking(False)
        result = sock.connect_ex(("127.0.0.1", port))
        if result == 0:
            return True
        if result in (errno.ENOTCONN, 10035, 10036, 115):
            _, writable, _ = select.select([], [sock], [], 0.12)
            if not writable:
                return False
            return sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0
        return False
    except Exception:
        return False
    finally:
        sock.close()


def _existing_app(port: int) -> bool:
    """Fast loopback-only identity check (never goes through a system proxy)."""
    if not _port_in_use(port):
        return False
    connection = None
    try:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.7)
        connection.request("GET", "/api/ping")
        response = connection.getresponse()
        raw = response.read(2048)
        data = json.loads(raw.decode("utf-8"))
        return bool(response.status == 200 and data.get("ok") and data.get("app") == APP_ID)
    except Exception:
        return False
    finally:
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass


def open_app_window(url: str) -> None:
    if os.environ.get("AI_HANDWRITING_NO_BROWSER") == "1":
        return
    edge_candidates = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for edge in edge_candidates:
        if edge.is_file():
            profile = DATA_DIR / "edge_profile"
            profile.mkdir(parents=True, exist_ok=True)
            args = [
                str(edge),
                f"--app={url}",
                "--window-size=1500,980",
                "--window-position=90,40",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=msEdgeFirstRunExperience",
                "--disable-sync",
                f"--user-data-dir={profile}",
            ]
            try:
                subprocess.Popen(args, close_fds=True)
                return
            except Exception:
                logging.getLogger("ai_handwriting.launcher").exception("Edge launch failed")
    webbrowser.open(url)


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 手写工坊 local server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.no_browser:
        os.environ["AI_HANDWRITING_NO_BROWSER"] = "1"

    setup_logging()
    log = logging.getLogger("ai_handwriting.launcher")

    # Reuse an already-running instance if the port belongs to this app.
    for candidate in range(args.port, args.port + 12):
        if _existing_app(candidate):
            url = f"http://127.0.0.1:{candidate}"
            log.info("Existing instance found at %s", url)
            open_app_window(url)
            return 0

    app = create_app()
    from werkzeug.serving import make_server

    server = None
    port = args.port
    for candidate in range(args.port, args.port + 12):
        if _port_in_use(candidate):
            continue
        try:
            server = make_server("127.0.0.1", candidate, app, threaded=True)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        log.error("No free local port found")
        return 1

    _server_holder["server"] = server
    url = f"http://127.0.0.1:{port}"
    log.info("%s v%s listening at %s", APP_NAME, APP_VERSION, url)

    # Warm the local model in the background so the first AI click feels quick.
    if os.environ.get("AI_HANDWRITING_NO_PRELOAD") != "1":
        local_writer.preload_async()

    def _idle_monitor() -> None:
        while True:
            time.sleep(60)
            if time.time() - _last_activity > IDLE_TIMEOUT_SECONDS:
                log.info("Idle timeout reached; shutting down")
                try:
                    server.shutdown()  # type: ignore[attr-defined]
                except Exception:
                    pass
                return

    threading.Thread(target=_idle_monitor, name="idle-monitor", daemon=True).start()
    if os.environ.get("AI_HANDWRITING_NO_BROWSER") != "1":
        threading.Thread(target=lambda: (time.sleep(0.9), open_app_window(url)), daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        local_writer.stop()
        try:
            server.server_close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

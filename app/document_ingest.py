# -*- coding: utf-8 -*-
"""Local document ingestion for AI 手写工坊.

Everything here runs on this machine:
  * .docx  -> python-docx (paragraphs + tables, in document order)
  * .pdf   -> PyMuPDF text layer; pages without text fall back to RapidOCR
  * images -> RapidOCR (Chinese + English, ONNX, CPU)
  * .txt/.md/.csv/.json -> text, with UTF-8 / GB18030 / Big5 decoding
"""
from __future__ import annotations

import io
import re
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_TEXT_CHARS = 30000
MAX_OCR_PAGES = 24
MAX_IMAGE_SIDE = 2600

TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".log"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SUPPORTED_EXTENSIONS = {".docx", ".pdf", *TEXT_EXTENSIONS, *IMAGE_EXTENSIONS}


class IngestError(ValueError):
    """User-facing document-ingestion error."""


_ocr_engine = None
_ocr_lock = threading.Lock()
_ocr_infer_lock = threading.Lock()


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except Exception as exc:  # pragma: no cover - dependency is bundled by setup.ps1
            raise IngestError(
                "本地 OCR 组件没有安装好（rapidocr-onnxruntime）。请重新运行 setup.ps1，"
                "或先把图片/扫描 PDF 里的文字复制出来再粘贴。"
            ) from exc
        with _ocr_lock:
            if _ocr_engine is None:
                _ocr_engine = RapidOCR()
    return _ocr_engine


def _join_ocr_fragments(fragments: list[str]) -> str:
    out = ""
    for frag in fragments:
        frag = (frag or "").strip()
        if not frag:
            continue
        if out and out[-1].isascii() and out[-1].isalnum() and frag[0].isascii() and frag[0].isalnum():
            out += " "
        out += frag
    return out


def _ocr_result_to_text(result: Any) -> str:
    """Group OCR boxes into reading lines and return clean text."""
    items = result or []
    rows: list[dict[str, Any]] = []
    for entry in items:
        try:
            box, text, score = entry
            text = str(text or "").strip()
            if not text:
                continue
            xs = [float(pt[0]) for pt in box]
            ys = [float(pt[1]) for pt in box]
            rows.append(
                {
                    "text": text,
                    "x0": min(xs),
                    "x1": max(xs),
                    "y0": min(ys),
                    "y1": max(ys),
                    "yc": (min(ys) + max(ys)) / 2.0,
                    "h": max(1.0, max(ys) - min(ys)),
                    "score": float(score) if score is not None else 1.0,
                }
            )
        except Exception:
            continue
    if not rows:
        return ""
    heights = sorted(r["h"] for r in rows)
    median_h = heights[len(heights) // 2]
    rows.sort(key=lambda r: (r["yc"], r["x0"]))
    lines: list[list[dict[str, Any]]] = []
    line_centers: list[float] = []
    for row in rows:
        placed = False
        for idx in range(len(lines) - 1, -1, -1):
            if abs(row["yc"] - line_centers[idx]) <= max(8.0, median_h * 0.62):
                lines[idx].append(row)
                n = len(lines[idx])
                line_centers[idx] = sum(r["yc"] for r in lines[idx]) / n
                placed = True
                break
        if not placed:
            lines.append([row])
            line_centers.append(row["yc"])
    order = sorted(range(len(lines)), key=lambda i: line_centers[i])
    out_lines: list[str] = []
    for idx in order:
        line = sorted(lines[idx], key=lambda r: r["x0"])
        text = _join_ocr_fragments([r["text"] for r in line])
        if text:
            out_lines.append(text)
    return "\n".join(out_lines)


def _ocr_image(image: Image.Image) -> str:
    engine = _get_ocr_engine()
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA"):
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[-1])
        image = background
    else:
        image = image.convert("RGB")
    if max(image.size) > MAX_IMAGE_SIDE:
        scale = MAX_IMAGE_SIDE / max(image.size)
        image = image.resize((max(1, int(image.width * scale)), max(1, int(image.height * scale))), Image.Resampling.LANCZOS)
    try:
        import numpy as np

        array = np.asarray(image)
        bgr = array[:, :, ::-1].copy()
        with _ocr_infer_lock:
            result, _ = engine(bgr)
    except Exception as exc:
        raise IngestError(f"图片文字识别没有成功：{exc}") from exc
    return _ocr_result_to_text(result)


def _clean_text(text: str) -> str:
    text = (text or "").replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for raw in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw).strip()
        if line:
            lines.append(line)
    # Collapse extra blank lines and keep up to MAX_TEXT_CHARS characters.
    joined = "\n".join(lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined[:MAX_TEXT_CHARS].strip()


def _title_from_filename(filename: str) -> str:
    stem = Path(filename or "").stem.strip()
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    if not stem:
        return ""
    return stem[:40]


def extract_docx(data: bytes) -> tuple[str, dict[str, Any]]:
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except Exception as exc:  # pragma: no cover
        raise IngestError("Word 解析组件未安装（python-docx）。") from exc
    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:
        raise IngestError("这个 Word 文件打不开，请确认是有效的 .docx 文件。") from exc

    parts: list[str] = []
    warnings: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        tag = str(getattr(child, "tag", ""))
        if tag.endswith("}p"):
            try:
                paragraph = Paragraph(child, document)
                text = (paragraph.text or "").strip()
                if text:
                    parts.append(text)
            except Exception:
                continue
        elif tag.endswith("}tbl"):
            try:
                table = Table(child, document)
                for row in table.rows:
                    cells = []
                    for cell in row.cells:
                        cell_text = " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
                        cells.append(cell_text)
                    line = "　".join(cells).strip("　")
                    if line:
                        parts.append(line)
            except Exception:
                warnings.append("文档中的一个表格没有完全读取。")
        elif tag.endswith("}sdt"):
            # Structured document tags (content controls) may contain paragraphs.
            try:
                for sub in child.iter():
                    if str(getattr(sub, "tag", "")).endswith("}p"):
                        texts = [t.text for t in sub.iter() if str(getattr(t, "tag", "")).endswith("}t") and t.text]
                        line = "".join(texts).strip()
                        if line:
                            parts.append(line)
            except Exception:
                continue
    text = _clean_text("\n".join(parts))
    if not text:
        raise IngestError("这个 Word 文件里没有找到文字。")
    return text, {"parser": "python-docx", "warnings": warnings}


def _join_wrapped_lines(text: str) -> str:
    """Join PDF/OCR wrapped lines into paragraphs using punctuation as a cue."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if len(lines) <= 1:
        return "\n".join(lines)
    paragraphs: list[str] = []
    buf = ""
    for idx, line in enumerate(lines):
        if not buf:
            buf = line
        else:
            chinese_boundary = bool(re.search(r"[\u4e00-\u9fff]", buf[-1:] + line[:1]))
            buf += ("" if chinese_boundary else " ") + line
        if re.search(r"[。！？!?；;：:]$", line) or len(line) <= 8 or idx == len(lines) - 1:
            paragraphs.append(buf)
            buf = ""
    if buf:
        paragraphs.append(buf)
    return "\n".join(paragraphs)


def _pdf_open(data: bytes):
    try:
        from pypdf import PdfReader
        import pypdfium2 as pdfium
    except Exception as exc:  # pragma: no cover
        raise IngestError("PDF 解析组件未安装（pypdf / pypdfium2）。") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                ok = reader.decrypt("")
            except Exception:
                ok = 0
            if not ok:
                raise IngestError("这个 PDF 有密码保护，请先解除密码后再导入。")
        doc = pdfium.PdfDocument(data)
    except IngestError:
        raise
    except Exception as exc:
        raise IngestError("这个 PDF 打不开，请确认文件完整。") from exc
    return reader, doc


def extract_pdf(data: bytes) -> tuple[str, dict[str, Any]]:
    reader, pdfium_doc = _pdf_open(data)
    try:
        pages = len(reader.pages)
        if pages == 0:
            raise IngestError("这个 PDF 没有页面。")
        pages = min(pages, 80)
        chunks: list[str] = []
        ocr_pages = 0
        text_pages = 0
        warnings: list[str] = []
        for page_index in range(pages):
            page = reader.pages[page_index]
            text = ""
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            text = _clean_text(_join_wrapped_lines(text))
            if len(re.sub(r"\s", "", text)) >= 12:
                chunks.append(text)
                text_pages += 1
                continue
            # Scanned / image-only page -> local OCR.
            if ocr_pages >= MAX_OCR_PAGES:
                warnings.append(f"扫描页较多，只识别了前 {MAX_OCR_PAGES} 页。")
                continue
            try:
                pdf_page = pdfium_doc[page_index]
                bitmap = pdf_page.render(scale=180 / 72)
                image = bitmap.to_pil()
                try:
                    pdf_page.close()
                except Exception:
                    pass
                ocr_text = _clean_text(_join_wrapped_lines(_ocr_image(image)))
                if ocr_text:
                    chunks.append(ocr_text)
                    ocr_pages += 1
            except IngestError:
                raise
            except Exception as exc:
                warnings.append(f"第 {page_index + 1} 页识别没有成功：{exc}")
        if pages < len(reader.pages):
            warnings.append(f"文档较长，只读取了前 {pages} 页。")
        combined = _clean_text("\n".join(chunks))
        if not combined:
            raise IngestError("没有从 PDF 里识别到文字；扫描件请确保图片清晰后再试。")
        return combined, {
            "parser": "pypdf" + (" + RapidOCR" if ocr_pages else ""),
            "pages": len(reader.pages),
            "text_pages": text_pages,
            "ocr_pages": ocr_pages,
            "warnings": warnings,
        }
    finally:
        try:
            pdfium_doc.close()
        except Exception:
            pass


def extract_image(data: bytes) -> tuple[str, dict[str, Any]]:
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:
        raise IngestError("这个图片打不开，请换成 JPG / PNG / WebP 再试。") from exc
    text = _clean_text(_ocr_image(image))
    if not text:
        raise IngestError("没有从图片里识别到文字；请确保光线均匀、文字清晰。")
    return text, {"parser": "RapidOCR", "ocr_pages": 1, "warnings": []}


def extract_text_file(data: bytes) -> tuple[str, dict[str, Any]]:
    text = ""
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5", "latin-1"):
        try:
            text = data.decode(encoding)
            if encoding in ("utf-8-sig", "utf-8", "gb18030", "big5") or not text:
                break
        except UnicodeDecodeError:
            continue
    text = _clean_text(text)
    if not text:
        raise IngestError("这个文本文件是空的。")
    return text, {"parser": "text", "warnings": []}


def ingest_document(filename: str, data: bytes) -> dict[str, Any]:
    """Extract editable text from an uploaded document.

    Returns {text, title, meta, filename}. Raises IngestError for user-facing problems.
    """
    if not data:
        raise IngestError("上传的文件是空的。")
    if len(data) > MAX_UPLOAD_BYTES:
        raise IngestError("文件超过 30 MB，请压缩或拆分成多个文件后再上传。")
    suffix = Path(filename or "").suffix.lower()
    if suffix == ".doc":
        raise IngestError("旧版 .doc 请先在 Word 里另存为 .docx 再上传。")
    if suffix not in SUPPORTED_EXTENSIONS:
        raise IngestError(
            "暂不支持这个文件格式。可上传 .docx / .pdf / 图片（JPG、PNG、WebP）/ .txt / .md / .csv。"
        )
    started = time.perf_counter()
    warnings: list[str] = []
    if suffix == ".docx":
        text, info = extract_docx(data)
    elif suffix == ".pdf":
        text, info = extract_pdf(data)
    elif suffix in IMAGE_EXTENSIONS:
        text, info = extract_image(data)
    elif suffix in TEXT_EXTENSIONS:
        text, info = extract_text_file(data)
    else:  # pragma: no cover
        raise IngestError("暂不支持这个文件格式。")
    warnings.extend(info.get("warnings") or [])
    meta = {
        "filename": filename,
        "extension": suffix,
        "chars": len(re.sub(r"\s", "", text)),
        "parser": info.get("parser", ""),
        "pages": info.get("pages"),
        "text_pages": info.get("text_pages"),
        "ocr_pages": info.get("ocr_pages", 0),
        "warnings": warnings,
        "elapsed": round(time.perf_counter() - started, 2),
    }
    return {
        "ok": True,
        "text": text,
        "title": _title_from_filename(filename),
        "filename": filename,
        "meta": meta,
    }

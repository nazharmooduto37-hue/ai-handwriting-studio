# -*- coding: utf-8 -*-
"""Handwriting renderer: Handright + procedural paper + PDF/PNG export."""
from __future__ import annotations

import io
import json
import math
import random
import re
import secrets
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from handright import Template, handwrite

try:  # Feature is exported by handright >= 8
    from handright import Feature
except Exception:  # pragma: no cover
    Feature = None

from config import (
    A4_H,
    A4_W,
    DPI,
    FONT_DEFS,
    INK_OPTIONS,
    OUTPUTS_DIR,
    PAPER_DEFS,
)

PAPER_COLORS = {
    "white": (252, 250, 245),
    "lined": (253, 251, 246),
    "grid": (251, 249, 242),
    "dotted": (252, 250, 244),
    "kraft": (235, 223, 199),
}

MAX_TEXT_CHARS = 8000
KEEP_OUTPUT_DIRS = 60


class RenderError(ValueError):
    """A user-facing rendering problem."""


def available_fonts() -> list[dict[str, Any]]:
    out = []
    for item in FONT_DEFS:
        if Path(item["file"]).is_file():
            out.append({**{k: v for k, v in item.items() if k != "file"}})
    if not out:
        raise RenderError("字体目录为空，请将字体文件放到 fonts/ 目录。")
    return out


def resolve_font(font_id: str | None) -> dict[str, Any]:
    fonts = [f for f in FONT_DEFS if Path(f["file"]).is_file()]
    for f in fonts:
        if f["id"] == font_id:
            return f
    if not fonts:
        raise RenderError("没有找到可用字体，请检查 fonts/ 目录。")
    return fonts[0]


def normalize_ink(ink_hex: str | None) -> tuple[int, int, int]:
    value = (ink_hex or "#1f2d4d").strip()
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        for opt in INK_OPTIONS:
            if opt["id"] == ink_hex:
                value = opt["hex"]
                break
        else:
            value = "#1f2d4d"
    return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _clamp(value: Any, low: float, high: float, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    if not math.isfinite(number):
        number = default
    return max(low, min(high, number))


def _lighter(color: tuple[int, int, int], amount: float = 0.25) -> tuple[int, int, int]:
    return tuple(int(c + (255 - c) * amount) for c in color)  # type: ignore[return-value]


def _clean_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = re.sub(r"</?think>", "", text, flags=re.I)
    lines: list[str] = []
    for raw in text.split("\n"):
        line = raw.strip().replace("\t", "　")
        if not line:
            continue
        # AI models sometimes wrap the output in light Markdown; strip it.
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\*\*(.+?)\*\*$", r"\1", line)
        line = line.replace("**", "")
        lines.append(line)
    return "\n".join(lines)


def prepare_body(text: str, indent: bool = True) -> tuple[str, int]:
    cleaned = _clean_text(text)
    if not cleaned:
        raise RenderError("还没有可誊写的内容，请先输入或让 AI 生成文稿。")
    if len(cleaned) > MAX_TEXT_CHARS:
        raise RenderError(f"文稿过长（{len(cleaned)} 字），请控制在 {MAX_TEXT_CHARS} 字以内。")

    paragraphs: list[str] = []
    for line in cleaned.split("\n"):
        line = line.strip()
        if not line:
            continue
        # The user may already have typed full-width leading spaces.
        if indent and not re.match(r"^[　\s]", line):
            if not re.match(r"^[#>*\-•·\d]+[\.、)）]?\s*", line):
                line = "　　" + line
        paragraphs.append(line)
    body = "\n".join(paragraphs)
    count = len(re.sub(r"\s", "", body))
    return body, count


def _paper_texture(paper_id: str, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed % (2**32 - 1))
    base = PAPER_COLORS.get(paper_id, PAPER_COLORS["white"])

    # Build the subtle paper grain at half resolution and upscale it. This is
    # visually identical for a texture this soft, and four times faster.
    sw, sh = A4_W // 2, A4_H // 2
    small_noise = rng.normal(128, 20, (sh // 3 + 1, sw // 3 + 1)).clip(0, 255).astype(np.uint8)
    delta = (
        np.asarray(
            Image.fromarray(small_noise, "L").resize((sw, sh), Image.Resampling.BICUBIC),
            dtype=np.int16,
        )
        - 128
    )
    gain = 0.085 if paper_id != "kraft" else 0.14
    arr = np.empty((sh, sw, 3), dtype=np.uint8)
    for channel in range(3):
        arr[..., channel] = np.clip(base[channel] + delta * gain, 0, 255).astype(np.uint8)
    low = Image.fromarray(arr, "RGB")
    image = low.resize((A4_W, A4_H), Image.Resampling.BICUBIC)

    # A soft, warm light falloff at the edges.
    vignette = Image.new("L", (sw, sh), 0)
    vd = ImageDraw.Draw(vignette)
    vd.rectangle([0, 0, sw - 1, sh - 1], outline=255, width=60)
    vignette = vignette.filter(ImageFilter.GaussianBlur(60))
    dark = Image.new("RGB", (sw, sh), (120, 105, 85))
    low = Image.composite(dark, low, vignette.point(lambda p: int(p * 0.06)))
    return low.resize((A4_W, A4_H), Image.Resampling.BICUBIC)


def _grid_metrics(font_size: int, body_top: int, bottom_margin: int) -> dict[str, int]:
    word_spacing = 8
    cell = font_size + word_spacing
    side = 190
    cols = max(8, int((A4_W - 2 * side) / cell))
    grid_left = (A4_W - cols * cell) // 2
    rows = max(6, int((A4_H - body_top - bottom_margin) / cell))
    return {
        "cell": cell,
        "word_spacing": word_spacing,
        "cols": cols,
        "rows": rows,
        "grid_left": grid_left,
        "grid_top": body_top,
    }


def _make_background(
    paper_id: str,
    *,
    font_size: int,
    line_spacing: int,
    body_top: int,
    bottom_margin: int,
    seed: int,
) -> tuple[Image.Image, dict[str, int] | None]:
    image = _paper_texture(paper_id, seed)
    draw = ImageDraw.Draw(image, "RGBA")
    grid: dict[str, int] | None = None

    if paper_id == "grid":
        grid = _grid_metrics(font_size, body_top, bottom_margin)
        cell, cols, rows = grid["cell"], grid["cols"], grid["rows"]
        x0, y0 = grid["grid_left"], grid["grid_top"]
        x1, y1 = x0 + cols * cell, y0 + rows * cell
        line_color = (118, 151, 133, 150)
        for c in range(cols + 1):
            x = x0 + c * cell
            draw.line([(x, y0), (x, y1)], fill=line_color, width=2)
        for r in range(rows + 1):
            y = y0 + r * cell
            draw.line([(x0, y), (x1, y)], fill=line_color, width=2)
        draw.rectangle([x0, y0, x1, y1], outline=(95, 128, 110, 185), width=3)
        return image, grid

    if paper_id in ("lined", "kraft"):
        if paper_id == "lined":
            line_color = (124, 148, 185, 135)
            margin_color = (192, 110, 104, 120)
        else:
            line_color = (159, 137, 103, 130)
            margin_color = (140, 112, 78, 95)
        top = body_top + line_spacing - font_size
        first_baseline = top + int(font_size * 0.9)
        y = first_baseline
        while y <= A4_H - bottom_margin + 10:
            draw.line([(190, y), (A4_W - 190, y)], fill=line_color, width=2)
            y += line_spacing
        margin_x = 156
        draw.line([(margin_x, 140), (margin_x, A4_H - 150)], fill=margin_color, width=2)
        if paper_id == "kraft":
            rng = random.Random(seed)
            for _ in range(420):
                fx = rng.randint(0, A4_W - 1)
                fy = rng.randint(0, A4_H - 1)
                fl = rng.randint(12, 48)
                ang = rng.uniform(-0.35, 0.35)
                ex = int(fx + fl * math.cos(ang))
                ey = int(fy + fl * math.sin(ang))
                draw.line([(fx, fy), (ex, ey)], fill=(120, 96, 62, 22), width=1)

    if paper_id == "dotted":
        step_x = 46
        top = body_top + line_spacing - font_size
        first_baseline = top + int(font_size * 0.9)
        y = first_baseline
        while y <= A4_H - bottom_margin + 10:
            for x in range(205, A4_W - 200, step_x):
                draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(135, 146, 160, 125))
            y += line_spacing

    return image, grid


def _draw_header_and_footer(
    pages: list[Image.Image],
    *,
    font_path: Path,
    title: str,
    meta: str,
    ink: tuple[int, int, int],
    show_page_numbers: bool,
) -> None:
    if not pages:
        return
    draw = ImageDraw.Draw(pages[0])
    max_width = A4_W - 2 * 300

    if title:
        size = 118
        title_font = None
        box = None
        while size >= 72:
            title_font = ImageFont.truetype(str(font_path), size)
            box = draw.textbbox((0, 0), title, font=title_font, anchor="mt")
            if (box[2] - box[0]) <= max_width:
                break
            size -= 6
        if title_font is not None:
            draw.text((A4_W // 2, 138), title, font=title_font, fill=ink, anchor="mt")

    if meta:
        meta_font = ImageFont.truetype(str(font_path), 52)
        draw.text(
            (A4_W - 210, 290),
            meta,
            font=meta_font,
            fill=_lighter(ink, 0.10),
            anchor="rt",
        )

    if show_page_numbers:
        number_font = ImageFont.truetype(str(font_path), 46)
        light_ink = _lighter(ink, 0.28)
        for index, page in enumerate(pages, start=1):
            d = ImageDraw.Draw(page)
            d.text(
                (A4_W // 2, A4_H - 135),
                f"— {index} —",
                font=number_font,
                fill=light_ink,
                anchor="mt",
            )


def _prune_outputs() -> None:
    if not OUTPUTS_DIR.exists():
        return
    dirs = [p for p in OUTPUTS_DIR.iterdir() if p.is_dir()]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for old in dirs[KEEP_OUTPUT_DIRS:]:
        shutil.rmtree(old, ignore_errors=True)


def _safe_filename(name: str, default: str = "手写稿") -> str:
    name = re.sub(r"[\\/:*?\"<>|\r\n]+", " ", name or "").strip()
    name = re.sub(r"\s+", " ", name)
    return name[:40] or default


def _export_pdf(png_paths: list[Path], pdf_path: Path) -> None:
    try:
        import img2pdf

        pdf_bytes = img2pdf.convert([str(p) for p in png_paths])
        pdf_path.write_bytes(pdf_bytes)
    except Exception:
        first, *rest = [Image.open(p).convert("RGB") for p in png_paths]
        first.save(pdf_path, "PDF", resolution=DPI, save_all=True, append_images=rest)


def render_handwriting(
    *,
    text: str,
    title: str = "",
    signature: str = "",
    font_id: str = "yozai",
    paper_id: str = "lined",
    ink_hex: str = "#1f2d4d",
    neatness: float = 76,
    font_size: float = 86,
    line_spacing: float = 116,
    show_page_numbers: bool = True,
    indent: bool = True,
    seed: int | None = None,
) -> dict[str, Any]:
    """Render text and return metadata with URLs served by the Flask app."""
    t0 = time.perf_counter()
    title = (title or "").strip()[:80]
    signature = (signature or "").strip()[:80]
    font = resolve_font(font_id)
    font_path = Path(font["file"])
    paper_id = paper_id if paper_id in {p["id"] for p in PAPER_DEFS} else "lined"
    ink = normalize_ink(ink_hex)
    neatness = _clamp(neatness, 0, 100, 76)
    font_size = int(round(_clamp(font_size, 68, 104, 86)))
    line_spacing = int(round(_clamp(line_spacing, 96, 158, 116)))
    line_spacing = max(line_spacing, font_size + 18)
    seed = int(seed) if seed is not None else secrets.randbelow(2**31 - 1)

    body, char_count = prepare_body(text, indent=indent)

    has_header = bool(title or signature)
    if title and signature:
        body_top = 432
    elif title:
        body_top = 402
    elif signature:
        body_top = 362
    else:
        body_top = 226
    bottom_margin = 222

    background, grid = _make_background(
        paper_id,
        font_size=font_size,
        line_spacing=line_spacing,
        body_top=body_top,
        bottom_margin=bottom_margin,
        seed=seed,
    )

    wild = 1.0 - neatness / 100.0
    line_sigma = 0.6 + 2.4 * wild
    font_sigma = 0.25 + 1.9 * wild
    word_sigma = 0.3 + 1.9 * wild
    x_sigma = 0.7 + 4.8 * wild
    y_sigma = 0.5 + 3.8 * wild
    theta_sigma = 0.008 + 0.060 * wild

    font_obj = ImageFont.truetype(str(font_path), font_size)

    if grid is not None:
        left_margin = grid["grid_left"]
        # Leave the last grid column as a "squeeze cell" for trailing
        # punctuation. Without this, Handright lets a comma after the last
        # character spill one whole cell past the printed grid.
        right_margin = A4_W - (grid["grid_left"] + (grid["cols"] - 1) * grid["cell"])
        template = Template(
            background=background,
            font=font_obj,
            line_spacing=grid["cell"],
            fill=ink,
            left_margin=left_margin,
            top_margin=body_top,
            right_margin=right_margin,
            bottom_margin=bottom_margin,
            word_spacing=grid["word_spacing"],
            line_spacing_sigma=line_sigma * 0.5,
            font_size_sigma=0.0,
            word_spacing_sigma=0.25 + 1.2 * wild,
            perturb_x_sigma=x_sigma * 0.75,
            perturb_y_sigma=y_sigma * 0.75,
            perturb_theta_sigma=theta_sigma * 0.75,
            features=frozenset({Feature.GRID_LAYOUT}) if Feature is not None else frozenset(),
        )
    else:
        template = Template(
            background=background,
            font=font_obj,
            line_spacing=line_spacing,
            fill=ink,
            left_margin=205,
            top_margin=body_top,
            right_margin=205,
            bottom_margin=bottom_margin,
            word_spacing=6,
            line_spacing_sigma=line_sigma,
            font_size_sigma=font_sigma,
            word_spacing_sigma=word_sigma,
            perturb_x_sigma=x_sigma,
            perturb_y_sigma=y_sigma,
            perturb_theta_sigma=theta_sigma,
        )

    try:
        images = list(handwrite(body, template, seed=seed))
    except Exception as exc:  # Handright LayoutError etc.
        raise RenderError(f"排版没有成功：{exc}") from exc

    if not images:
        raise RenderError("没有生成任何页面，请检查文稿内容。")

    _draw_header_and_footer(
        images,
        font_path=font_path,
        title=title,
        meta=signature,
        ink=ink,
        show_page_numbers=show_page_numbers,
    )

    stamp = datetime.now()
    out_id = stamp.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    out_dir = OUTPUTS_DIR / out_id
    out_dir.mkdir(parents=True, exist_ok=True)

    png_paths: list[Path] = []
    pages_payload: list[dict[str, str]] = []
    for index, image in enumerate(images, start=1):
        png_path = out_dir / f"page-{index}.png"
        image.save(png_path, "PNG", dpi=(DPI, DPI), compress_level=3)

        preview = image.copy()
        preview.thumbnail((1150, 1628), Image.Resampling.LANCZOS)
        preview_path = out_dir / f"preview-{index}.jpg"
        preview.save(preview_path, "JPEG", quality=86, optimize=False)
        png_paths.append(png_path)
        pages_payload.append(
            {
                "page": index,
                "png": f"/outputs/{out_id}/page-{index}.png",
                "preview": f"/outputs/{out_id}/preview-{index}.jpg",
            }
        )

    pdf_name = "手写稿.pdf"
    _export_pdf(png_paths, out_dir / pdf_name)
    elapsed = round(time.perf_counter() - t0, 2)
    title_for_file = _safe_filename(title or (body.replace("　", "").split("\n")[0][:18]), "手写稿")
    date_part = stamp.strftime("%Y%m%d")
    download_stem = f"{title_for_file}_{date_part}"

    paper_name = next((p["name"] for p in PAPER_DEFS if p["id"] == paper_id), paper_id)
    meta = {
        "id": out_id,
        "title": title,
        "signature": signature,
        "char_count": char_count,
        "page_count": len(images),
        "font_id": font["id"],
        "font_name": font["name"],
        "paper_id": paper_id,
        "paper_name": paper_name,
        "ink_hex": f"#{ink[0]:02x}{ink[1]:02x}{ink[2]:02x}",
        "neatness": neatness,
        "font_size": font_size,
        "line_spacing": line_spacing,
        "seed": seed,
        "elapsed": elapsed,
        "created_at": stamp.strftime("%Y-%m-%d %H:%M:%S"),
        "download_stem": download_stem,
        "pdf_name": pdf_name,
        "pages": pages_payload,
        "preview": pages_payload[0]["preview"],
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    _prune_outputs()
    return meta


def list_outputs(limit: int = 12) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if not OUTPUTS_DIR.exists():
        return items
    dirs = [p for p in OUTPUTS_DIR.iterdir() if p.is_dir()]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for path in dirs[:limit]:
        meta_file = path / "meta.json"
        if not meta_file.exists():
            continue
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            items.append(meta)
        except Exception:
            continue
    return items


def load_output(out_id: str) -> dict[str, Any] | None:
    if not re.fullmatch(r"[0-9a-zA-Z\-]{6,40}", out_id or ""):
        return None
    meta_file = OUTPUTS_DIR / out_id / "meta.json"
    if not meta_file.is_file():
        return None
    try:
        return json.loads(meta_file.read_text(encoding="utf-8"))
    except Exception:
        return None


def make_font_samples(static_dir: Path) -> None:
    """Generate small transparent PNG samples showing each font's style."""
    sample_dir = static_dir / "font-samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    for item in FONT_DEFS:
        path = Path(item["file"])
        if not path.is_file():
            continue
        target = sample_dir / f"{item['id']}.png"
        if target.exists() and target.stat().st_mtime >= path.stat().st_mtime:
            continue
        image = Image.new("RGBA", (250, 120), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype(str(path), 66)
            draw.text((125, 56), "手写", font=font, fill=(31, 45, 77, 255), anchor="mm")
            font_small = ImageFont.truetype(str(path), 26)
            draw.text((125, 104), "春风得意", font=font_small, fill=(90, 98, 110, 230), anchor="mm")
            image.save(target, "PNG")
        except Exception:
            continue

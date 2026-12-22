# -*- coding: utf-8 -*-
"""Handwriting renderer: Handright + real paper textures + ink simulation.

v1.1 rendering pipeline
-----------------------
1. Paper: AI-generated blank paper scans (white / cream / kraft) are cropped,
   graded and combined with worn printed rules (lines / grid / dots).
2. Ink: Handright lays out the text on a clean white canvas; the resulting ink
   alpha is smoothly warped, bled and multiplied into the paper so the paper
   fibres stay visible through the ink.
3. Presentation: a flat "scan" page for PDF/printing plus a "photo" scene
   (perspective page on a wooden desk with shadows, warm light and grain).
"""
from __future__ import annotations

import json
import math
import random
import re
import secrets
import shutil
import threading
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
from scipy import ndimage

import handright._core as hr_core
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
    PRESENTATION_DEFS,
    STATIC_DIR,
)
from font_store import (
    get_personal_glyph,
    list_custom_fonts,
    list_custom_papers,
    list_personal_fonts,
)

MAX_TEXT_CHARS = 8000
KEEP_OUTPUT_DIRS = 60

TEXTURE_DIR = STATIC_DIR / "textures"
TEXTURE_FILES = {
    "white": "paper_white.jpg",
    "cream": "paper_cream.jpg",
    "kraft": "paper_kraft.jpg",
    "desk": "desk_wood.jpg",
}
PAPER_TO_TEXTURE = {
    "white": "white",
    "lined": "cream",
    "grid": "white",
    "dotted": "white",
    "kraft": "kraft",
}
PAPER_BASE_COLORS = {
    "white": (250, 248, 242),
    "lined": (253, 251, 246),
    "grid": (251, 249, 242),
    "dotted": (252, 250, 244),
    "kraft": (226, 208, 177),
}
PHOTO_W, PHOTO_H = 2400, 1800
PHOTO_PREVIEW = (1200, 900)


class RenderError(ValueError):
    """A user-facing rendering problem."""


# ---------------------------------------------------------------------------
# Fonts / text / simple helpers
# ---------------------------------------------------------------------------
def _font_ready(path: str | Path) -> bool:
    p = Path(path)
    try:
        return p.is_file() and p.stat().st_size > 100_000
    except OSError:
        return False


def _all_font_catalog() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in FONT_DEFS:
        if _font_ready(item["file"]):
            out.append({**item, "kind": "builtin"})
    try:
        for item in list_custom_fonts():
            if _font_ready(item["file"]):
                out.append({**item, "kind": "custom"})
        for item in list_personal_fonts():
            if _font_ready(item["file"]):
                out.append({**item, "kind": "personal"})
    except Exception:
        # A broken user asset index should never take the built-in app down.
        pass
    return out


def available_fonts() -> list[dict[str, Any]]:
    out = []
    for item in _all_font_catalog():
        entry = {k: v for k, v in item.items() if k != "file"}
        entry["sample_url"] = f"/static/font-samples/{item['id']}.png"
        out.append(entry)
    if not out:
        raise RenderError("字体目录为空，请将字体文件放到 fonts/ 目录。")
    return out


def resolve_font(font_id: str | None) -> dict[str, Any]:
    fonts = _all_font_catalog()
    for f in fonts:
        if f["id"] == font_id:
            return f
    if not fonts:
        raise RenderError("没有找到可用字体，请检查 fonts/ 目录。")
    return fonts[0]


def _paper_catalog() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{**item, "kind": "builtin"} for item in PAPER_DEFS]
    try:
        out.extend(list_custom_papers())
    except Exception:
        pass
    return out


def _custom_paper_file(paper_id: str) -> Path | None:
    try:
        for item in list_custom_papers():
            if item["id"] == paper_id:
                path = Path(item["file"])
                if path.is_file():
                    return path
    except Exception:
        pass
    return None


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


@lru_cache(maxsize=128)
def _truetype(path_str: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path_str, size)


def _clamp(value: Any, low: float, high: float, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    if not math.isfinite(number):
        number = default
    return max(low, min(high, number))


def _clean_text(text: str) -> str:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u200b", "").replace("\ufeff", "")
    text = re.sub(r"</?think>", "", text, flags=re.I)
    lines: list[str] = []
    for raw in text.split("\n"):
        line = raw.strip().replace("\t", "　")
        if not line:
            continue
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
        if indent and not re.match(r"^[　\s]", line):
            if not re.match(r"^[#>*\-•·\d]+[\.、)）]?\s*", line):
                line = "　　" + line
        paragraphs.append(line)
    body = "\n".join(paragraphs)
    count = len(re.sub(r"\s", "", body))
    return body, count


# ---------------------------------------------------------------------------
# Real paper textures
# ---------------------------------------------------------------------------
@lru_cache(maxsize=8)
def _load_texture(name: str) -> Image.Image | None:
    path = TEXTURE_DIR / name
    if not path.is_file():
        return None
    try:
        return Image.open(path).convert("RGB")
    except Exception:
        return None


def _fallback_paper(paper_id: str, seed: int) -> Image.Image:
    """Procedural fallback if a texture asset is missing."""
    rng = np.random.default_rng(seed % (2**32 - 1))
    base = np.array(PAPER_BASE_COLORS.get(paper_id, PAPER_BASE_COLORS["white"]), dtype=np.float32)
    fine = rng.normal(0, 1, (A4_H, A4_W)).astype(np.float32)
    cloud = rng.normal(0, 1, (40, 28)).astype(np.float32)
    cloud = np.asarray(
        Image.fromarray(cloud, mode="F").resize((A4_W, A4_H), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    arr = base[None, None, :] + fine[..., None] * 2.1 + cloud[..., None] * 2.8
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _paper_texture(paper_id: str, seed: int) -> Image.Image:
    """Load a real scanned-paper texture, crop to A4 ratio, grade and vary it."""
    custom_path = _custom_paper_file(paper_id)
    is_custom = custom_path is not None
    if is_custom:
        try:
            src = Image.open(custom_path).convert("RGB")
        except Exception:
            src = None
    else:
        key = PAPER_TO_TEXTURE.get(paper_id, "white")
        src = _load_texture(TEXTURE_FILES.get(key, ""))
    if src is None:
        return _fallback_paper(paper_id, seed)

    rng = random.Random(seed ^ 0x5EEDF00D)
    if not is_custom:
        if rng.random() < 0.5:
            src = ImageOps.mirror(src)
        if rng.random() < 0.30:
            src = ImageOps.flip(src)
    w, h = src.size
    target_ratio = A4_W / A4_H

    zoom = rng.uniform(0.92, 1.0)
    cw, ch = max(2, int(w * zoom)), max(2, int(h * zoom))
    slack_x, slack_y = w - cw, h - ch
    cx = slack_x // 2 + (rng.randint(-slack_x // 3, slack_x // 3) if slack_x > 2 else 0)
    cy = slack_y // 2 + (rng.randint(-slack_y // 3, slack_y // 3) if slack_y > 2 else 0)
    cx = max(0, min(slack_x, cx))
    cy = max(0, min(slack_y, cy))
    if cw / ch > target_ratio:
        new_w = int(ch * target_ratio)
        cx += rng.randint(0, max(0, cw - new_w))
        cw = new_w
    else:
        new_h = int(cw / target_ratio)
        cy += rng.randint(0, max(0, ch - new_h))
        ch = new_h
    image = src.crop((cx, cy, cx + cw, cy + ch)).resize((A4_W, A4_H), Image.Resampling.LANCZOS)
    image = image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=34, threshold=2))

    grade = {
        "white": (1.075, 0.82, 1.0),
        "lined": (1.045, 0.92, 1.0),
        "grid": (1.05, 0.86, 1.0),
        "dotted": (1.06, 0.85, 1.0),
        "kraft": (1.03, 1.0, 1.04),
    }.get(paper_id, (1.0, 1.0, 1.0) if is_custom else (1.04, 0.9, 1.0))
    image = ImageEnhance.Brightness(image).enhance(grade[0] * rng.uniform(0.985, 1.012))
    image = ImageEnhance.Color(image).enhance(grade[1])
    image = ImageEnhance.Contrast(image).enhance(grade[2])
    return image


def _wavy_line(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    color: tuple[int, int, int],
    alpha: int,
    rng: random.Random,
    *,
    width: int = 2,
    wobble: float = 0.6,
    gap_chance: float = 0.03,
    segment: tuple[int, int] = (46, 128),
) -> None:
    """Draw a printed rule as slightly wobbly, unevenly inked segments."""
    horizontal = abs(y1 - y0) < abs(x1 - x0)
    length = abs(x1 - x0) if horizontal else abs(y1 - y0)
    pos = 0.0
    phase = rng.uniform(0, math.tau)
    freq = rng.uniform(0.0025, 0.0065)
    while pos < length:
        step = rng.randint(*segment)
        end = min(length, pos + step)
        off = math.sin(pos * freq + phase) * wobble + rng.uniform(-0.35, 0.35)
        a = max(16, min(255, int(alpha * rng.uniform(0.76, 1.0))))
        if horizontal:
            a0 = (x0 + pos, y0 + off)
            a1 = (x0 + end + 1.4, y0 + off)
            draw.line([a0, a1], fill=(*color, a), width=width)
            draw.line(
                [(x0 + pos, y0 + off + 1.1), (x0 + end + 1.4, y0 + off + 1.1)],
                fill=(*color, int(a * 0.22)),
                width=width + 2,
            )
        else:
            a0 = (x0 + off, y0 + pos)
            a1 = (x0 + off, y0 + end + 1.4)
            draw.line([a0, a1], fill=(*color, a), width=width)
            draw.line(
                [(x0 + off + 1.1, y0 + pos), (x0 + off + 1.1, y0 + end + 1.4)],
                fill=(*color, int(a * 0.22)),
                width=width + 2,
            )
        pos = end + rng.choice((0, 0, 1, 1))
        if rng.random() < gap_chance:
            # A tiny nib skip, not a whole missing segment.
            pos += rng.randint(1, 3)


def _grid_metrics(
    font_size: int, body_top: int, bottom_margin: int, word_spacing: int = 8
) -> dict[str, int]:
    word_spacing = max(2, min(28, int(word_spacing)))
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
    word_spacing: int = 8,
) -> tuple[Image.Image, dict[str, int] | None]:
    """Real textured paper + worn printed rules, multiplied into the sheet."""
    image = _paper_texture(paper_id, seed)
    rng = random.Random(seed ^ 0x11AE5)
    layer = Image.new("RGB", (A4_W, A4_H), (255, 255, 255))
    draw = ImageDraw.Draw(layer, "RGBA")
    grid: dict[str, int] | None = None

    if paper_id == "grid":
        grid = _grid_metrics(font_size, body_top, bottom_margin, word_spacing)
        cell, cols, rows = grid["cell"], grid["cols"], grid["rows"]
        x0, y0 = grid["grid_left"], grid["grid_top"]
        x1, y1 = x0 + cols * cell, y0 + rows * cell
        line_color = (100, 132, 113)
        for c in range(cols + 1):
            x = x0 + c * cell
            _wavy_line(
                draw, x, y0, x, y1, line_color, 98, rng,
                width=2, wobble=0.35, gap_chance=0.02, segment=(70, 190),
            )
        for r in range(rows + 1):
            y = y0 + r * cell
            _wavy_line(
                draw, x0, y, x1, y, line_color, 98, rng,
                width=2, wobble=0.35, gap_chance=0.02, segment=(70, 190),
            )
        _wavy_line(draw, x0, y0, x1, y0, (88, 120, 101), 165, rng, width=3, wobble=0.25, gap_chance=0.0)
        _wavy_line(draw, x0, y1, x1, y1, (88, 120, 101), 165, rng, width=3, wobble=0.25, gap_chance=0.0)
        _wavy_line(draw, x0, y0, x0, y1, (88, 120, 101), 165, rng, width=3, wobble=0.25, gap_chance=0.0)
        _wavy_line(draw, x1, y0, x1, y1, (88, 120, 101), 165, rng, width=3, wobble=0.25, gap_chance=0.0)
    elif paper_id in ("lined", "kraft"):
        if paper_id == "lined":
            line_color, margin_color = (86, 110, 147), (166, 88, 83)
        else:
            line_color, margin_color = (128, 106, 74), (118, 88, 60)
        top = body_top + line_spacing - font_size
        first_baseline = top + int(font_size * 0.9)
        y = first_baseline
        while y <= A4_H - bottom_margin + 10:
            _wavy_line(
                draw, 190, y, A4_W - 190, y, line_color, 122, rng,
                width=2, wobble=0.65, gap_chance=0.035, segment=(70, 175),
            )
            y += line_spacing
        _wavy_line(
            draw, 156, 140, 156, A4_H - 150, margin_color, 100, rng,
            width=2, wobble=0.45, gap_chance=0.02, segment=(110, 240),
        )
    elif paper_id == "dotted":
        step_x = 46
        top = body_top + line_spacing - font_size
        first_baseline = top + int(font_size * 0.9)
        y = first_baseline
        dot_color = (98, 112, 130)
        while y <= A4_H - bottom_margin + 10:
            for x in range(205, A4_W - 200, step_x):
                r = rng.uniform(1.6, 2.15)
                a = int(rng.uniform(120, 190))
                px = x + rng.uniform(-0.5, 0.5)
                py = y + rng.uniform(-0.5, 0.5)
                draw.ellipse([px - r, py - r, px + r, py + r], fill=(*dot_color, a))
            y += line_spacing
    # Soften slightly, then multiply onto the paper so fibres show through.
    layer = layer.filter(ImageFilter.GaussianBlur(0.42))
    image = ImageChops.multiply(image, layer)
    return image, grid


# ---------------------------------------------------------------------------
# Ink layer: Handright text -> alpha mask -> realistic ink on paper
# ---------------------------------------------------------------------------
def _glyph_variant_mask(
    font: ImageFont.FreeTypeFont,
    ch: str,
    rng: random.Random,
    np_rng: np.random.Generator,
    *,
    sx: float = 1.0,
    sy: float = 1.0,
    rot_sigma: float = 0.0,
    shear_sigma: float = 0.0,
    elastic: float = 0.0,
    sprite: Image.Image | None = None,
) -> tuple[Image.Image, int, float, float]:
    """Render one glyph occurrence with a slightly different skeleton.

    Each call applies its own scale / rotation / shear and a small elastic warp
    to the glyph outline, so repeated characters ("的", "奶", "我") are never
    pixel-identical copies of one font outline.
    """
    size = int(font.size)
    cs = max(48, int(size * 2.2) + 24)
    glyph = Image.new("L", (cs, cs), 0)
    if sprite is not None:
        # User-written glyph: scale to the base font's size, then apply the
        # exact same per-occurrence warp as a font-backed glyph.
        target = max(8, int(size * 0.94))
        sprite = sprite.copy()
        sprite.thumbnail((target, target), Image.Resampling.LANCZOS)
        glyph.paste(sprite, (int(cs / 2.0 - sprite.width / 2.0), int(cs / 2.0 - sprite.height / 2.0)))
    else:
        ImageDraw.Draw(glyph).text((cs / 2.0, cs / 2.0), ch, font=font, fill=255, anchor="mm")
    theta = rng.gauss(0, rot_sigma) if rot_sigma else 0.0
    shear = rng.gauss(0, shear_sigma) if shear_sigma else 0.0
    c, s = math.cos(theta), math.sin(theta)
    forward = (
        np.array([[c, -s], [s, c]], dtype=np.float64)
        @ np.array([[1.0, shear], [0.0, 1.0]], dtype=np.float64)
        @ np.array([[sx, 0.0], [0.0, sy]], dtype=np.float64)
    )
    inv = np.linalg.inv(forward)
    cx = cy = cs / 2.0
    a, b = inv[0]
    d, e = inv[1]
    coeffs = (a, b, cx - a * cx - b * cy, d, e, cy - d * cx - e * cy)
    glyph = glyph.transform((cs, cs), Image.Transform.AFFINE, coeffs, Image.Resampling.BICUBIC)

    if elastic > 0.05:
        arr = np.asarray(glyph, dtype=np.float32)
        low_dx = np_rng.normal(0, 1, (4, 4)).astype(np.float32) * elastic
        low_dy = np_rng.normal(0, 1, (4, 4)).astype(np.float32) * elastic
        dx = np.asarray(
            Image.fromarray(low_dx, mode="F").resize((cs, cs), Image.Resampling.BICUBIC),
            dtype=np.float32,
        )
        dy = np.asarray(
            Image.fromarray(low_dy, mode="F").resize((cs, cs), Image.Resampling.BICUBIC),
            dtype=np.float32,
        )
        yy, xx = np.mgrid[0:cs, 0:cs].astype(np.float32)
        arr = ndimage.map_coordinates(arr, [yy + dy, xx + dx], order=1, mode="constant", cval=0.0, prefilter=False)
        glyph = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "L")
    bbox = glyph.getbbox()
    if bbox:
        ink_cx = (bbox[0] + bbox[2]) / 2.0
        ink_cy = (bbox[1] + bbox[3]) / 2.0
    else:
        ink_cx = ink_cy = cs / 2.0
    return glyph, cs, ink_cx, ink_cy


def _draw_loose_line(
    mask: Image.Image,
    text: str,
    font_path: Path,
    size: int,
    y: int,
    fill: int,
    rng: random.Random,
    *,
    align: str = "center",
    x_anchor: int = A4_W // 2,
    max_width: int = 1800,
    jitter_y: float = 2.4,
    jitter_rot: float = 2.4,
    tracking: float = 0.97,
    shape_warp: float = 1.6,
    spacing_jitter: float = 1.0,
    glyph_provider: Callable[[str], Image.Image | None] | None = None,
) -> None:
    """Draw a handwritten-style line using the same glyph variant engine as body."""
    text = text.strip()
    if not text:
        return
    path_str = str(font_path)
    while size > 40:
        font = _truetype(path_str, size)
        widths = [font.getlength(ch) for ch in text]
        total = sum(widths) * tracking
        if total <= max_width:
            break
        size -= 4
    font = _truetype(path_str, size)
    widths = [font.getlength(ch) for ch in text]
    total = sum(widths) * tracking
    if align == "right":
        x = x_anchor - total
    elif align == "left":
        x = x_anchor
    else:
        x = x_anchor - total / 2.0

    np_rng = np.random.default_rng(rng.randrange(1, 2**31 - 1))
    size_span = 4 if size >= 90 else 2
    size_choices = tuple(range(-size_span, size_span + 1)) + (0, 0)
    rot_sigma = math.radians(jitter_rot)
    for ch, adv in zip(text, widths):
        if ch.strip():
            char_size = max(14, size + rng.choice(size_choices))
            char_font = _truetype(path_str, char_size)
            glyph, cs, ink_cx, ink_cy = _glyph_variant_mask(
                char_font,
                ch,
                rng,
                np_rng,
                sx=1.0 + rng.gauss(0, 0.030),
                sy=1.0 + rng.gauss(0, 0.030),
                rot_sigma=rot_sigma,
                shear_sigma=0.016 + shape_warp * 0.010,
                elastic=shape_warp * (0.8 + rng.random() * 0.5),
                sprite=glyph_provider(ch) if glyph_provider is not None else None,
            )
            if fill < 255:
                gain = fill / 255.0
                glyph = glyph.point(lambda p, g=gain: int(p * g))
            target_cx = x + adv / 2.0 + rng.gauss(0, jitter_y * 0.40)
            target_cy = y + size * 0.50 + rng.gauss(0, jitter_y)
            px = int(round(target_cx - ink_cx))
            py = int(round(target_cy - ink_cy))
            mask.paste(255, (px, py), glyph)
        x += max(4.0, adv * tracking + rng.gauss(0.0, spacing_jitter))


def _text_alpha_masks(
    page_count: int,
    *,
    font_path: Path,
    title: str,
    meta: str,
    show_page_numbers: bool,
    glyph_provider: Callable[[str], Image.Image | None] | None = None,
) -> list[np.ndarray]:
    if page_count <= 0:
        return []
    masks = [Image.new("L", (A4_W, A4_H), 0) for _ in range(page_count)]
    if title or meta:
        rng = random.Random(0x71A1 + len(title) * 131 + len(meta) * 17)
        max_width = A4_W - 2 * 300
        if title:
            _draw_loose_line(
                masks[0], title, font_path, 118, 138, 255, rng,
                align="center", x_anchor=A4_W // 2, max_width=max_width,
                jitter_y=3.4, jitter_rot=3.2, tracking=0.955, shape_warp=2.2, spacing_jitter=1.8,
                glyph_provider=glyph_provider,
            )
        if meta:
            _draw_loose_line(
                masks[0], meta, font_path, 52, 294, 226, rng,
                align="right", x_anchor=A4_W - 210, max_width=max_width,
                jitter_y=1.6, jitter_rot=2.0, tracking=0.98, shape_warp=1.25, spacing_jitter=0.8,
                glyph_provider=glyph_provider,
            )
    if show_page_numbers:
        for index, mask in enumerate(masks, start=1):
            number_rng = random.Random(0x9911 + index * 37)
            _draw_loose_line(
                mask, f"— {index} —", font_path, 46, A4_H - 135, 190, number_rng,
                align="center", x_anchor=A4_W // 2, max_width=500,
                jitter_y=1.1, jitter_rot=1.8, tracking=0.99, shape_warp=1.2, spacing_jitter=0.5,
                glyph_provider=glyph_provider,
            )
    return [np.asarray(mask, dtype=np.float32) for mask in masks]


_HANDRIGHT_PATCH_LOCK = threading.Lock()


def _render_body_pages(
    body: str,
    template: Template,
    seed: int,
    *,
    wild: float,
    grid: dict[str, int] | None,
    glyph_provider: Callable[[str], Image.Image | None] | None = None,
) -> tuple[list[Image.Image], list[list[dict[str, Any]]]]:
    """Run Handright with per-glyph variants patched into its draw routine.

    Handright keeps its own line/grid layout, but every drawn character is
    replaced by a freshly warped variant (independent scale, rotation, shear
    and elastic bend). This is what makes repeated characters look written
    twice by a human instead of stamped from one outline.
    """
    draw_rng = random.Random((seed ^ 0x9E3779B9) & 0x7FFFFFFF)
    np_rng = np.random.default_rng((seed ^ 0x51ED270B) & 0x7FFFFFFF)
    original_draw_char = hr_core._draw_char
    is_grid = grid is not None
    cell = int(grid["cell"]) if grid else 0
    grid_word_spacing = int(grid["word_spacing"]) if grid else 0
    marks_by_image: dict[int, list[dict[str, Any]]] = {}
    page_key_order: list[int] = []

    def variant_draw_char(draw, char: str, xy: tuple[float, float], font) -> int:
        left, top, right, bottom = font.getbbox(char)
        advance = right - left
        if not char.strip():
            return original_draw_char(draw, char, xy, font)
        if is_grid:
            sx = draw_rng.uniform(0.88, 0.95)
            sy = draw_rng.uniform(0.88, 0.95)
            glyph, cs, ink_cx, ink_cy = _glyph_variant_mask(
                font, char, draw_rng, np_rng,
                sx=sx, sy=sy,
                rot_sigma=0.014 + 0.028 * wild,
                shear_sigma=0.010 + 0.028 * wild,
                elastic=0.75 + 0.95 * wild,
                sprite=glyph_provider(char) if glyph_provider is not None else None,
            )
            # Keep the em-box centred in the cell, but preserve the glyph's
            # natural position inside that em-box (so commas stay low-left and
            # words don't float in the middle of a cell).
            em = font.size
            glyph_scale = 0.915
            natural_dx = ((left + right) / 2.0 - em * 0.5) * glyph_scale
            natural_dy = ((top + bottom) / 2.0 - em * 0.5) * glyph_scale
            cx_target = (
                xy[0] + cell * 0.5 + natural_dx
                + draw_rng.gauss(0, 0.8 + 1.5 * wild)
            )
            cy_target = (
                xy[1] - grid_word_spacing + cell * 0.5 + natural_dy
                + draw_rng.gauss(0, 0.8 + 1.5 * wild)
            )
        else:
            glyph, cs, ink_cx, ink_cy = _glyph_variant_mask(
                font, char, draw_rng, np_rng,
                sx=1.0 + draw_rng.gauss(0, 0.012 + 0.022 * wild),
                sy=1.0 + draw_rng.gauss(0, 0.016 + 0.024 * wild),
                rot_sigma=0.011 + 0.025 * wild,
                shear_sigma=0.008 + 0.022 * wild,
                elastic=0.60 + 0.95 * wild,
                sprite=glyph_provider(char) if glyph_provider is not None else None,
            )
            cx_target = (
                xy[0] + (left + right) / 2.0
                + draw_rng.gauss(0, 0.25 + 0.65 * wild)
            )
            cy_target = (
                xy[1] + (top + bottom) / 2.0
                + draw_rng.gauss(0, 0.35 + 0.75 * wild)
            )
        px = int(round(cx_target - ink_cx))
        py = int(round(cy_target - ink_cy))
        glyph_bin = glyph.point(lambda p: 255 if p > 72 else 0).convert("1")
        try:
            draw.bitmap((px, py), glyph_bin, fill=255)
        except Exception:
            draw._image.paste(255, (px, py), glyph_bin)
        try:
            image_id = id(draw._image)
            if image_id not in marks_by_image:
                marks_by_image[image_id] = []
                page_key_order.append(image_id)
            marks_by_image[image_id].append(
                {
                    "char": char,
                    "cx": float(cx_target),
                    "cy": float(cy_target),
                    "size": float(cell * 0.82 if is_grid else font.size),
                }
            )
        except Exception:
            pass
        return advance

    with _HANDRIGHT_PATCH_LOCK:
        hr_core._draw_char = variant_draw_char
        try:
            pages = list(handwrite(body, template, seed=seed))
        finally:
            hr_core._draw_char = original_draw_char
    marks_by_page = [marks_by_image.get(key, []) for key in page_key_order]
    if len(marks_by_page) < len(pages):
        marks_by_page += [[] for _ in range(len(pages) - len(marks_by_page))]
    return pages, marks_by_page[: len(pages)]


TYPO_MAP = {
    "的": "地", "地": "的", "得": "的", "在": "再", "再": "在", "做": "作", "作": "做",
    "他": "她", "她": "他", "它": "他", "己": "已", "已": "己", "未": "末", "末": "未",
    "人": "入", "入": "人", "大": "太", "太": "大", "白": "百", "百": "白", "木": "本",
    "本": "木", "目": "日", "日": "目", "千": "干", "干": "千", "土": "士", "士": "土",
    "王": "玉", "玉": "王", "天": "夫", "夫": "天", "问": "间", "间": "问", "进": "近",
    "近": "进", "快": "块", "块": "快", "清": "情", "情": "清", "请": "情", "带": "戴",
    "戴": "带", "象": "像", "像": "象", "座": "坐", "坐": "座", "拨": "拔", "拔": "拨",
    "幸": "辛", "辛": "幸", "买": "卖", "卖": "买", "准": "淮", "淮": "准",
}

_CORRECTION_SKIP = set("，。、；：！？…—（）《》“”‘’【】,.!?;:\"'()[]{}—… ")


def _apply_typos(body: str, rate: float, seed: int) -> tuple[str, int]:
    """Deliberately replace a few characters with look-alike wrong characters."""
    if rate <= 0:
        return body, 0
    rng = random.Random(seed ^ 0x7A17)
    out: list[str] = []
    count = 0
    probability = min(1.0, max(0.0, rate / 100.0))
    for ch in body:
        replacement = TYPO_MAP.get(ch)
        if replacement and rng.random() < probability:
            out.append(replacement)
            count += 1
        else:
            out.append(ch)
    return "".join(out), count


def _apply_corrections(
    alpha: np.ndarray,
    marks: list[dict[str, Any]],
    rate: float,
    seed: int,
    font_path: Path,
    glyph_provider: Callable[[str], Image.Image | None] | None = None,
) -> np.ndarray:
    """Cross out some characters with pen scribbles and rewrite them small above."""
    if not marks or rate <= 0:
        return alpha
    probability = min(1.0, max(0.0, rate / 100.0))
    rng = random.Random(seed ^ 0x51C0)
    np_rng = np.random.default_rng((seed ^ 0x51C0) & 0x7FFFFFFF)
    selected = [
        m for m in marks
        if str(m.get("char") or "").strip()
        and m.get("char") not in _CORRECTION_SKIP
        and rng.random() < probability
    ]
    if not selected:
        return alpha
    overlay = Image.new("L", (A4_W, A4_H), 0)
    draw = ImageDraw.Draw(overlay)
    for mark in selected:
        char = str(mark.get("char") or "")
        cx, cy = float(mark["cx"]), float(mark["cy"])
        size = max(34.0, float(mark.get("size") or 80.0))
        left, right = cx - size * 0.48, cx + size * 0.48
        width = max(3, int(size * 0.055))
        # Slashing passes, like a pen quickly crossing out a wrong character.
        draw.line(
            [(left, cy + size * 0.20 + rng.uniform(-3, 3)), (right, cy - size * 0.16 + rng.uniform(-3, 3))],
            fill=rng.randint(210, 250), width=width,
        )
        draw.line(
            [(left + size * 0.04, cy - size * 0.12), (right - size * 0.02, cy + size * 0.22)],
            fill=rng.randint(190, 240), width=max(2, width - 1),
        )
        # A couple of loose loops/overshoots.
        for _ in range(rng.randint(1, 2)):
            pts = []
            for _t in range(rng.randint(5, 8)):
                pts.append(
                    (
                        cx + rng.uniform(-0.44, 0.44) * size,
                        cy + rng.uniform(-0.30, 0.32) * size,
                    )
                )
            draw.line(pts, fill=rng.randint(170, 225), width=max(2, width - 1), joint="curve")
        # Rewrite the correct character in smaller hand above/right.
        try:
            csize = max(26, int(size * 0.56))
            cfont = _truetype(str(font_path), csize)
            glyph, cs, ink_cx, ink_cy = _glyph_variant_mask(
                cfont, char, rng, np_rng,
                sx=1.0 + rng.gauss(0, 0.025),
                sy=1.0 + rng.gauss(0, 0.025),
                rot_sigma=0.035, shear_sigma=0.025, elastic=1.0,
                sprite=glyph_provider(char) if glyph_provider is not None else None,
            )
            tx = cx + size * 0.34 + rng.gauss(0, size * 0.035)
            ty = cy - size * 0.60 + rng.gauss(0, size * 0.035)
            px = int(round(tx - ink_cx))
            py = int(round(ty - ink_cy))
            overlay.paste(255, (px, py), glyph)
        except Exception:
            pass
    return np.maximum(alpha, np.asarray(overlay, dtype=np.float32))


def _warp_alpha(
    alpha: np.ndarray,
    seed: int,
    wild: float,
    *,
    bg: Image.Image | None = None,
    strength: float = 1.0,
    line_step: float = 116.0,
    line_top: float = 226.0,
) -> np.ndarray:
    """Line-level rhythm (start / baseline / slant) + paper-crease following."""
    rng = np.random.default_rng(seed & 0x7FFFFFFF)
    h, w = alpha.shape
    small_dx = rng.normal(0, 1, (14, 10)).astype(np.float32)
    small_dy = rng.normal(0, 1, (14, 10)).astype(np.float32)
    dx = np.asarray(
        Image.fromarray(small_dx, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    dy = np.asarray(
        Image.fromarray(small_dy, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    X = np.arange(w, dtype=np.float32)[None, :]
    Y = np.arange(h, dtype=np.float32)[:, None]
    amp_x = 0.65 + 1.5 * wild
    amp_y = 0.9 + 2.0 * wild
    wave = 0.65 + 1.7 * wild
    wave_y = wave * np.sin(2 * np.pi * X / (w * rng.uniform(0.70, 1.20)) + rng.uniform(0, math.tau))
    wave_y = wave_y + wave * 0.28 * np.sin(2 * np.pi * Y / (h * rng.uniform(0.55, 0.9)) + rng.uniform(0, math.tau))
    slant = rng.uniform(-0.0017, 0.0017) * (X - w / 2.0)

    # One shared random gesture per text line: a slight start shift, baseline
    # shift and slant. Characters inside a line keep a coherent rhythm instead
    # of each jumping at random.
    step = max(32.0, float(line_step))
    n_lines = max(2, int(math.ceil(h / step)) + 3)
    line_dx = rng.normal(0, 0.7 + 1.5 * wild, n_lines).astype(np.float32)
    line_dy = rng.normal(0, 0.45 + 1.0 * wild, n_lines).astype(np.float32)
    line_slope = rng.normal(0, 0.0007 + 0.0017 * wild, n_lines).astype(np.float32)
    line_idx = np.clip(np.floor((Y - float(line_top)) / step), 0, n_lines - 1).astype(np.int32)
    ldx = np.take(line_dx, line_idx)
    ldy = np.take(line_dy, line_idx)
    lslope = np.take(line_slope, line_idx)
    line_tilt = (X - w / 2.0) * lslope

    # Small layout-scale elastic wobble (glyph-level variation is already done
    # when each character is drawn).
    mx, my = max(2, w // 38), max(2, h // 38)
    mid_dx = rng.normal(0, 1, (my, mx)).astype(np.float32)
    mid_dy = rng.normal(0, 1, (my, mx)).astype(np.float32)
    mdx = np.asarray(
        Image.fromarray(mid_dx, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    mdy = np.asarray(
        Image.fromarray(mid_dy, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    mid_amp = 0.20 + 0.45 * wild
    px = np.zeros((1, 1), dtype=np.float32)
    py = np.zeros((1, 1), dtype=np.float32)
    if bg is not None:
        # Ink follows the paper: displacement opposite the local brightness
        # gradient of the (blurred) sheet, so creases and bends carry the text.
        sw, sh = max(8, w // 10), max(8, h // 10)
        gray = bg.convert("L").resize((sw, sh), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(2.0))
        garr = np.asarray(gray, dtype=np.float32)
        gy, gx = np.gradient(garr)
        pdx = np.clip(-gx * 0.68, -3.0, 3.0).astype(np.float32)
        pdy = np.clip(-gy * 0.68, -3.0, 3.0).astype(np.float32)
        px = np.asarray(Image.fromarray(pdx, mode="F").resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32)
        py = np.asarray(Image.fromarray(pdy, mode="F").resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32)

    xx = X + (dx * amp_x + mdx * mid_amp + px + ldx) * strength
    yy = Y + (dy * amp_y + mdy * mid_amp + wave_y + slant + py + ldy + line_tilt) * strength
    out = ndimage.map_coordinates(alpha, [yy, xx], order=1, mode="constant", cval=0.0, prefilter=False)
    return np.clip(out, 0, 255).astype(np.float32)


def _composite_ink(
    paper: Image.Image,
    alpha: np.ndarray,
    ink_rgb: tuple[int, int, int],
    seed: int,
    *,
    opacity: float = 0.94,
) -> Image.Image:
    """Bleed, modulate and multiply ink onto the textured paper."""
    if float(alpha.max(initial=0.0)) < 1.0:
        return paper
    h, w = alpha.shape
    rng = np.random.default_rng((seed ^ 0x1EAF1234) & 0x7FFFFFFF)
    alpha_img = Image.fromarray(np.clip(alpha, 0, 255).astype(np.uint8), "L")
    core = np.asarray(alpha_img.filter(ImageFilter.GaussianBlur(0.62)), dtype=np.float32)
    halo = np.asarray(alpha_img.filter(ImageFilter.GaussianBlur(3.2)), dtype=np.float32)

    density_low = rng.normal(0, 1, (26, 18)).astype(np.float32)
    density = np.asarray(
        Image.fromarray(density_low, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    # Character-scale pen pressure: some strokes press harder, some fade.
    press_low = rng.normal(0, 1, (max(24, h // 34), max(18, w // 34))).astype(np.float32)
    pressure = np.asarray(
        Image.fromarray(press_low, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    # A faint horizontal "dry pen" streak makes ink density less mechanical.
    dry_low = rng.normal(0, 1, (max(30, h // 5), max(20, w // 14))).astype(np.float32)
    dry = np.asarray(
        Image.fromarray(dry_low, mode="F").resize((w, h), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    # Paper-fibre detail modulates ink absorption: ink sits *in* the sheet.
    sw, sh = max(16, w // 4), max(16, h // 4)
    paper_gray = np.asarray(paper.convert("L").resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.float32)
    detail = paper_gray - ndimage.gaussian_filter(paper_gray, 2.2)
    detail /= float(np.std(detail)) + 1e-5
    texture = np.asarray(
        Image.fromarray(detail.astype(np.float32), mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    a = core * 0.92 + halo * 0.25
    a *= np.clip(0.900 + density * 0.050 + pressure * 0.100 + dry * 0.034 + texture * 0.080, 0.50, 1.0)
    a = np.clip(a, 0, 255) / 255.0 * opacity

    paper_arr = np.asarray(paper, dtype=np.float32)
    ink = np.array(ink_rgb, dtype=np.float32) / 255.0
    # Slightly lift extremely dark ink so paper texture survives in black areas.
    ink = np.clip(ink * 0.94 + 0.045, 0.03, 1.0)
    out = paper_arr * (1.0 - a[..., None] * (1.0 - ink))
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def _apply_scan_finish(image: Image.Image, seed: int, strength: float = 1.0) -> Image.Image:
    """Add scan-like edge falloff, uneven illumination and fine grain."""
    rng = np.random.default_rng(seed & 0x7FFFFFFF)
    h, w = A4_H, A4_W
    arr = np.asarray(image, dtype=np.float32)
    low = rng.normal(0, 1, (16, 12)).astype(np.float32)
    field = np.asarray(
        Image.fromarray(low, mode="F").resize((w, h), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )
    yy = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    gx, gy = rng.uniform(-1, 1), rng.uniform(-1, 1)
    shade = 1.0 + (0.012 * (xx * gx + yy * gy) + 0.020 * field) * strength
    # A soft, shallow paper bend: lit on one side, slightly shaded on the other.
    bend_angle = rng.uniform(0.35, 2.75)
    bend_pos = rng.uniform(-0.35, 0.35)
    bend = xx * math.cos(bend_angle) + yy * math.sin(bend_angle)
    shade *= 1.0 - 0.028 * np.exp(-((bend - bend_pos) / 0.035) ** 2) * strength

    edge_x = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / (w * 0.060), 0, 1).astype(np.float32)
    edge_y = np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / (h * 0.038), 0, 1).astype(np.float32)
    edge = np.minimum(edge_x[None, :], edge_y[:, None])
    shade *= 1.0 - (1.0 - edge) ** 2 * 0.105 * strength

    grain_small = rng.normal(0, 1, (h // 2 + 1, w // 2 + 1)).astype(np.float32)
    grain = np.asarray(
        Image.fromarray(grain_small, mode="F").resize((w, h), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    arr = arr * shade[..., None] + grain[..., None] * 1.5 * strength
    result = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    # A few tiny dust specks and fibres, as on a real scanner bed.
    speck_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(speck_layer)
    for _ in range(int(rng.integers(10, 20))):
        sx = int(rng.integers(0, w))
        sy = int(rng.integers(0, h))
        sr = float(rng.uniform(0.8, 2.2))
        alpha = int(rng.integers(22, 58))
        tint = [int(v) for v in rng.integers(55, 115, size=3)]
        sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(*tint, alpha))
    for _ in range(int(rng.integers(2, 6))):
        sx, sy = int(rng.integers(0, w)), int(rng.integers(0, h))
        length = int(rng.integers(14, 46))
        angle = float(rng.uniform(0, math.tau))
        ex, ey = int(sx + length * math.cos(angle)), int(sy + length * math.sin(angle))
        sd.line([(sx, sy), (ex, ey)], fill=(98, 82, 60, int(rng.integers(16, 34))), width=1)
    return Image.alpha_composite(result.convert("RGBA"), speck_layer).convert("RGB")


# ---------------------------------------------------------------------------
# Photo scene: perspective paper on a wooden desk
# ---------------------------------------------------------------------------
def _homography_coeffs(dst_pts: list[tuple[float, float]], src_pts: list[tuple[float, float]]) -> list[float]:
    rows: list[list[float]] = []
    rhs: list[float] = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        rows.append([x, y, 1, 0, 0, 0, -x * u, -y * u])
        rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -x * v, -y * v])
        rhs.append(v)
    return np.linalg.solve(np.asarray(rows, dtype=np.float64), np.asarray(rhs, dtype=np.float64)).tolist()


def _make_photo_scene(page: Image.Image, seed: int) -> tuple[Image.Image, Image.Image]:
    rng = np.random.default_rng(seed & 0x7FFFFFFF)
    sw, sh = PHOTO_W, PHOTO_H
    desk = _load_texture(TEXTURE_FILES["desk"])
    if desk is None:
        desk = Image.new("RGB", (sw, sh), (122, 88, 57))
    else:
        if rng.random() < 0.5:
            desk = ImageOps.mirror(desk)
        centering = (float(rng.uniform(0.42, 0.58)), float(rng.uniform(0.44, 0.56)))
        desk = ImageOps.fit(desk, (sw, sh), method=Image.Resampling.LANCZOS, centering=centering)
        desk = desk.filter(ImageFilter.GaussianBlur(0.9))
        desk = ImageEnhance.Brightness(desk).enhance(float(rng.uniform(0.86, 0.94)))
        desk = ImageEnhance.Color(desk).enhance(0.93)

    # Page quad: slight perspective + tilt, positioned a little off-center.
    page_h = 1530.0
    page_w = page_h * A4_W / A4_H
    angle = math.radians(float(rng.uniform(-4.2, -1.0) if rng.random() < 0.55 else rng.uniform(1.0, 4.2)))
    cx = sw / 2.0 + float(rng.uniform(-65, 65))
    cy = sh / 2.0 + float(rng.uniform(-30, 30))
    top_inset = float(rng.uniform(4, 13))
    corners = [
        (-page_w / 2 + top_inset, -page_h / 2),
        (page_w / 2 - top_inset, -page_h / 2),
        (page_w / 2, page_h / 2),
        (-page_w / 2, page_h / 2),
    ]
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    quad = []
    for x, y in corners:
        rx = x * cos_a - y * sin_a + cx
        ry = x * sin_a + y * cos_a + cy
        quad.append((rx, ry))
    src_quad = [(0.0, 0.0), (float(A4_W), 0.0), (float(A4_W), float(A4_H)), (0.0, float(A4_H))]
    coeffs = _homography_coeffs(quad, src_quad)
    page_t = page.transform((sw, sh), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    src_mask = Image.new("L", (A4_W, A4_H), 255)
    mask_t = src_mask.transform((sw, sh), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    mask_np = np.asarray(mask_t, dtype=np.float32) / 255.0

    # Light the page as part of the scene (brighter top-left, softer bottom-right).
    page_np = np.asarray(page_t, dtype=np.float32)
    yy = np.linspace(0, 1, sh, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, sw, dtype=np.float32)[None, :]
    light = 1.045 - 0.10 * (0.55 * xx + 0.45 * yy) + 0.015 * float(rng.uniform(-1, 1)) * (xx - 0.5)
    page_np = page_np * light[..., None] * np.array([1.008, 1.0, 0.982], dtype=np.float32)[None, None, :]
    page_np = np.clip(page_np, 0, 255)

    # Two shadows: a wide ambient shadow and a tighter contact shadow.
    def shifted_blur(mask: Image.Image, dx: int, dy: int, radius: float, gain: float) -> np.ndarray:
        layer = Image.new("L", (sw, sh), 0)
        layer.paste(mask, (dx, dy))
        layer = layer.filter(ImageFilter.GaussianBlur(radius))
        return np.asarray(layer, dtype=np.float32) / 255.0 * gain

    ambient = shifted_blur(mask_t, int(24 + rng.uniform(-4, 4)), int(30 + rng.uniform(-4, 4)), 28, 0.50)
    contact = shifted_blur(mask_t, 6, 9, 7, 0.38)
    shadow = np.maximum(ambient, contact)

    scene = np.asarray(desk, dtype=np.float32)
    scene *= (1.0 - shadow[..., None] * 0.82)
    scene = scene * (1.0 - mask_np[..., None]) + page_np * mask_np[..., None]

    # A subtle lifted paper edge: light on the top-left, shade on the bottom-right.
    edge_mask = np.asarray(mask_t.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    edge_hi = np.clip(edge_mask - np.roll(edge_mask, 1, axis=0), 0, 1) * 0.18
    scene += edge_hi[..., None] * np.array([255, 250, 240], dtype=np.float32)[None, None, :]

    # Scene light falloff, vignette and camera grain.
    vignette = 1.0 - 0.11 * ((xx - 0.5) ** 2 * 1.35 + (yy - 0.5) ** 2)
    scene *= vignette[..., None]
    grain_small = rng.normal(0, 1, (sh // 2 + 1, sw // 2 + 1)).astype(np.float32)
    grain = np.asarray(
        Image.fromarray(grain_small, mode="F").resize((sw, sh), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    scene += grain[..., None] * 1.5
    scene = np.clip(scene, 0, 255).astype(np.uint8)
    photo = Image.fromarray(scene, "RGB")

    preview = photo.copy()
    preview.thumbnail(PHOTO_PREVIEW, Image.Resampling.LANCZOS)
    return photo, preview


# ---------------------------------------------------------------------------
# Output management / PDF
# ---------------------------------------------------------------------------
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


def _export_pdf(png_paths: list[Path], pdf_path: Path, dpi: int = DPI) -> None:
    try:
        import img2pdf

        pdf_bytes = img2pdf.convert([str(p) for p in png_paths])
        pdf_path.write_bytes(pdf_bytes)
    except Exception:
        first, *rest = [Image.open(p).convert("RGB") for p in png_paths]
        first.save(pdf_path, "PDF", resolution=dpi, save_all=True, append_images=rest)


# ---------------------------------------------------------------------------
# Main renderer
# ---------------------------------------------------------------------------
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
    presentation: str = "photo",
    position_messiness: float | None = None,
    stroke_messiness: float | None = None,
    correction_rate: float = 0.0,
    typo_rate: float = 0.0,
    word_spacing: float | None = None,
    dpi: int = 300,
    seed: int | None = None,
) -> dict[str, Any]:
    """Render text and return metadata with URLs served by the Flask app."""
    t0 = time.perf_counter()
    title = (title or "").strip()[:80]
    signature = (signature or "").strip()[:80]
    font = resolve_font(font_id)
    font_path = Path(font["file"])
    paper_catalog = _paper_catalog()
    paper_ids = {p["id"] for p in paper_catalog}
    paper_id = paper_id if paper_id in paper_ids else "lined"
    presentation = presentation if presentation in {p["id"] for p in PRESENTATION_DEFS} else "photo"
    ink = normalize_ink(ink_hex)
    neatness = _clamp(neatness, 0, 100, 76)
    font_size = int(round(_clamp(font_size, 68, 110, 86)))
    line_spacing = int(round(_clamp(line_spacing, 96, 158, 116)))
    line_spacing = max(line_spacing, font_size + 18)
    correction_rate = _clamp(correction_rate, 0, 100, 0)
    typo_rate = _clamp(typo_rate, 0, 100, 0)
    dpi = 600 if int(round(_clamp(dpi, 300, 600, 300))) >= 600 else 300
    seed = int(seed) if seed is not None else secrets.randbelow(2**31 - 1)

    body, char_count = prepare_body(text, indent=indent)
    body, typo_count = _apply_typos(body, typo_rate, seed)
    if title and signature:
        body_top = 432
    elif title:
        body_top = 402
    elif signature:
        body_top = 362
    else:
        body_top = 226
    bottom_margin = 222

    legacy_wild = 1.0 - neatness / 100.0
    if position_messiness is not None:
        layout_wild = 0.02 + 0.72 * _clamp(position_messiness, 0, 100, 28) / 100.0
    else:
        layout_wild = legacy_wild
    if stroke_messiness is not None:
        glyph_wild = 0.02 + 0.76 * _clamp(stroke_messiness, 0, 100, 28) / 100.0
    else:
        glyph_wild = legacy_wild
    layout_wild = _clamp(layout_wild, 0.0, 0.85, 0.22)
    glyph_wild = _clamp(glyph_wild, 0.0, 0.85, 0.22)

    # Geometry is computed from the same grid rules; ink is rendered on plain white.
    grid = _grid_metrics(font_size, body_top, bottom_margin, 8) if paper_id == "grid" else None
    if word_spacing is None:
        spacing_px = 8 if grid is not None else 6
    else:
        spacing_px = int(round(_clamp(word_spacing, 2, 24, 8)))
    if grid is not None:
        grid = _grid_metrics(font_size, body_top, bottom_margin, spacing_px)

    line_sigma = 0.9 + 2.8 * layout_wild
    font_sigma = 0.40 + 1.9 * layout_wild
    word_sigma = 0.40 + 1.85 * layout_wild
    x_sigma = 1.0 + 3.6 * layout_wild
    y_sigma = 0.9 + 3.1 * layout_wild
    theta_sigma = 0.015 + 0.055 * layout_wild

    # Optional personal handwriting glyphs (fallback = the base font).
    glyph_provider: Callable[[str], Image.Image | None] | None = None
    if font.get("kind") == "personal" and font.get("glyphs_dir"):
        glyph_cache: dict[str, Image.Image | None] = {}
        glyph_dir = str(font["glyphs_dir"])

        def _provider(ch: str) -> Image.Image | None:
            if ch not in glyph_cache:
                glyph_cache[ch] = get_personal_glyph(glyph_dir, ch)
            return glyph_cache[ch]

        glyph_provider = _provider

    font_obj = _truetype(str(font_path), font_size)
    white = Image.new("RGB", (A4_W, A4_H), (255, 255, 255))

    if grid is not None:
        left_margin = grid["grid_left"]
        right_margin = A4_W - (grid["grid_left"] + (grid["cols"] - 1) * grid["cell"])
        template = Template(
            background=white,
            font=font_obj,
            line_spacing=grid["cell"],
            fill=(0, 0, 0),
            left_margin=left_margin,
            top_margin=body_top,
            right_margin=right_margin,
            bottom_margin=bottom_margin,
            word_spacing=grid["word_spacing"],
            line_spacing_sigma=line_sigma * 0.5,
            font_size_sigma=0.0,
            word_spacing_sigma=0.35 + 1.6 * glyph_wild,
            perturb_x_sigma=x_sigma * 0.80,
            perturb_y_sigma=y_sigma * 0.80,
            perturb_theta_sigma=theta_sigma * 0.80,
            features=frozenset({Feature.GRID_LAYOUT}) if Feature is not None else frozenset(),
        )
    else:
        template = Template(
            background=white,
            font=font_obj,
            line_spacing=line_spacing,
            fill=(0, 0, 0),
            left_margin=205,
            top_margin=body_top,
            right_margin=205,
            bottom_margin=bottom_margin,
            word_spacing=spacing_px,
            line_spacing_sigma=line_sigma,
            font_size_sigma=font_sigma,
            word_spacing_sigma=word_sigma,
            perturb_x_sigma=x_sigma,
            perturb_y_sigma=y_sigma,
            perturb_theta_sigma=theta_sigma,
        )

    try:
        ink_pages, marks_by_page = _render_body_pages(
            body, template, seed, wild=glyph_wild, grid=grid, glyph_provider=glyph_provider
        )
    except Exception as exc:
        raise RenderError(f"排版没有成功：{exc}") from exc
    if not ink_pages:
        raise RenderError("没有生成任何页面，请检查文稿内容。")

    page_count = len(ink_pages)
    header_masks = _text_alpha_masks(
        page_count,
        font_path=font_path,
        title=title,
        meta=signature,
        show_page_numbers=show_page_numbers,
        glyph_provider=glyph_provider,
    )

    stamp = datetime.now()
    out_id = stamp.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(2)
    out_dir = OUTPUTS_DIR / out_id
    out_dir.mkdir(parents=True, exist_ok=True)

    png_paths: list[Path] = []
    pages_payload: list[dict[str, Any]] = []
    for index, ink_page in enumerate(ink_pages, start=1):
        page_seed = seed + index * 7919
        page_bg, _ = _make_background(
            paper_id,
            font_size=font_size,
            line_spacing=line_spacing,
            body_top=body_top,
            bottom_margin=bottom_margin,
            seed=page_seed,
            word_spacing=spacing_px,
        )
        # Handright paints black on white; treat darkness as ink coverage.
        body_alpha = 255.0 - np.asarray(ink_page.convert("L"), dtype=np.float32)
        alpha = np.maximum(body_alpha, header_masks[index - 1])
        if correction_rate > 0:
            alpha = _apply_corrections(
                alpha,
                marks_by_page[index - 1] if index - 1 < len(marks_by_page) else [],
                correction_rate,
                page_seed,
                font_path,
                glyph_provider,
            )
        alpha = _warp_alpha(
            alpha,
            page_seed,
            layout_wild,
            bg=page_bg,
            strength=0.72 if grid is not None else 1.0,
            line_step=float(grid["cell"]) if grid is not None else float(line_spacing),
            line_top=float(body_top),
        )
        page = _composite_ink(page_bg, alpha, ink, page_seed, opacity=0.97)
        # Unify paper and ink with one final optical softness before scanner grain.
        page = page.filter(ImageFilter.GaussianBlur(0.22))
        page = _apply_scan_finish(page, page_seed, strength=1.0)

        png_path = out_dir / f"page-{index}.png"
        if dpi == 600:
            page_out = page.resize((A4_W * 2, A4_H * 2), Image.Resampling.LANCZOS)
            page_out = page_out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=38, threshold=2))
        else:
            page_out = page
        page_out.save(png_path, "PNG", dpi=(dpi, dpi), compress_level=2)
        preview = page.copy()
        preview.thumbnail((1150, 1628), Image.Resampling.LANCZOS)
        preview_path = out_dir / f"preview-{index}.jpg"
        preview.save(preview_path, "JPEG", quality=87, optimize=False)

        photo_full, photo_preview = _make_photo_scene(page, page_seed + 404)
        if dpi == 600:
            photo_full = photo_full.resize((PHOTO_W * 2, PHOTO_H * 2), Image.Resampling.LANCZOS)
        photo_path = out_dir / f"photo-{index}.jpg"
        photo_full.save(photo_path, "JPEG", quality=92, optimize=False, subsampling=1)
        photo_preview_path = out_dir / f"photo-preview-{index}.jpg"
        photo_preview.save(photo_preview_path, "JPEG", quality=87, optimize=False)

        png_paths.append(png_path)
        pages_payload.append(
            {
                "page": index,
                "png": f"/outputs/{out_id}/page-{index}.png",
                "preview": f"/outputs/{out_id}/preview-{index}.jpg",
                "photo": f"/outputs/{out_id}/photo-{index}.jpg",
                "photo_preview": f"/outputs/{out_id}/photo-preview-{index}.jpg",
                "png_width": page_out.width,
                "png_height": page_out.height,
                "photo_width": photo_full.width,
                "photo_height": photo_full.height,
            }
        )

    pdf_name = "手写稿.pdf"
    _export_pdf(png_paths, out_dir / pdf_name, dpi=dpi)
    elapsed = round(time.perf_counter() - t0, 2)
    title_for_file = _safe_filename(title or (body.replace("　", "").split("\n")[0][:18]), "手写稿")
    date_part = stamp.strftime("%Y%m%d")
    download_stem = f"{title_for_file}_{date_part}"
    paper_name = next((p["name"] for p in paper_catalog if p["id"] == paper_id), paper_id)
    presentation_name = next(
        (p["name"] for p in PRESENTATION_DEFS if p["id"] == presentation), presentation
    )
    first_preview = (
        pages_payload[0]["photo_preview"] if presentation == "photo" else pages_payload[0]["preview"]
    )
    meta = {
        "id": out_id,
        "title": title,
        "signature": signature,
        "char_count": char_count,
        "page_count": page_count,
        "font_id": font["id"],
        "font_name": font["name"],
        "paper_id": paper_id,
        "paper_name": paper_name,
        "presentation": presentation,
        "presentation_name": presentation_name,
        "ink_hex": f"#{ink[0]:02x}{ink[1]:02x}{ink[2]:02x}",
        "neatness": neatness,
        "position_messiness": round(100 * max(0.0, (layout_wild - 0.02) / 0.72), 1),
        "stroke_messiness": round(100 * max(0.0, (glyph_wild - 0.02) / 0.76), 1),
        "correction_rate": round(correction_rate, 1),
        "typo_rate": round(typo_rate, 1),
        "typo_count": typo_count,
        "word_spacing": spacing_px,
        "dpi": dpi,
        "font_size": font_size,
        "line_spacing": line_spacing,
        "seed": seed,
        "elapsed": elapsed,
        "created_at": stamp.strftime("%Y-%m-%d %H:%M:%S"),
        "download_stem": download_stem,
        "pdf_name": pdf_name,
        "pages": pages_payload,
        "preview": first_preview,
        "version": "2.0",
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
            if "presentation" not in meta:
                meta["presentation"] = "scan"
                meta["presentation_name"] = "扫描纸面"
                meta["legacy"] = True
            for page in meta.get("pages", []):
                page.setdefault("photo", page.get("png", ""))
                page.setdefault("photo_preview", page.get("preview", ""))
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
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        if "presentation" not in meta:
            meta["presentation"] = "scan"
            meta["presentation_name"] = "扫描纸面"
            meta["legacy"] = True
        for page in meta.get("pages", []):
            page.setdefault("photo", page.get("png", ""))
            page.setdefault("photo_preview", page.get("preview", ""))
        return meta
    except Exception:
        return None


def make_font_samples(static_dir: Path) -> None:
    """Generate small transparent PNG samples showing each font's style."""
    sample_dir = static_dir / "font-samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    for item in FONT_DEFS:
        path = Path(item["file"])
        if not _font_ready(path):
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


def make_paper_thumbnails(static_dir: Path, force: bool = False) -> None:
    """Small real-texture swatches for the UI paper picker."""
    thumb_dir = static_dir / "paper-thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    for paper in PAPER_DEFS:
        paper_id = paper["id"]
        target = thumb_dir / f"{paper_id}.jpg"
        if target.exists() and not force:
            continue
        bg, grid = _make_background(
            paper_id,
            font_size=84,
            line_spacing=114,
            body_top=226,
            bottom_margin=222,
            seed=4242 + len(paper_id) * 97,
        )
        if paper_id == "grid" and grid:
            # Show a little more of the grid in the crop.
            box = (110, 180, A4_W - 110, 880)
        else:
            box = (80, 130, A4_W - 80, 780)
        swatch = bg.crop(box)
        swatch.thumbnail((360, 220), Image.Resampling.LANCZOS)
        swatch.save(target, "JPEG", quality=86, optimize=False)

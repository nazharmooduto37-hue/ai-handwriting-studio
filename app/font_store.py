# -*- coding: utf-8 -*-
"""User assets: custom fonts, custom paper backgrounds, personal glyph fonts."""
from __future__ import annotations

import base64
import binascii
import io
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from config import DATA_DIR, FONT_DEFS, ROOT, STATIC_DIR, WINDIR

CUSTOM_FONTS_DIR = DATA_DIR / "custom_fonts"
CUSTOM_PAPERS_DIR = DATA_DIR / "custom_papers"
PERSONAL_FONTS_DIR = DATA_DIR / "personal_fonts"
FONT_SAMPLE_DIR = STATIC_DIR / "font-samples"
PAPER_THUMB_DIR = STATIC_DIR / "paper-thumbs"

CUSTOM_FONT_EXTENSIONS = {".ttf", ".otf"}
CUSTOM_PAPER_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_FONT_BYTES = 50 * 1024 * 1024
MAX_PAPER_BYTES = 24 * 1024 * 1024
MAX_PERSONAL_GLYPHS = 400


class AssetError(ValueError):
    """User-facing problem with a custom font / paper / personal font."""


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def _load_index(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
    except Exception:
        pass
    return []


def _save_index(path: Path, items: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_stem(value: str, fallback: str = "asset") -> str:
    value = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_-]+", "-", (value or "").strip())
    value = value.strip("-_")[:40]
    return value or fallback


def _relpath(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:
        return path.as_posix()


def _abspath(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (ROOT / p)


def _sample_font(font_path: Path, target: Path, text: str = "手写") -> bool:
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        image = Image.new("RGBA", (250, 120), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(str(font_path), 66)
        draw.text((125, 56), text, font=font, fill=(31, 45, 77, 255), anchor="mm")
        font_small = ImageFont.truetype(str(font_path), 26)
        draw.text((125, 104), "春风得意", font=font_small, fill=(90, 98, 110, 230), anchor="mm")
        image.save(target, "PNG")
        return True
    except Exception:
        return False


def _base_font_entry(base_font_id: str | None) -> dict[str, Any] | None:
    for item in FONT_DEFS:
        if item["id"] == base_font_id and Path(item["file"]).is_file():
            return item
    for item in list_custom_fonts():
        if item["id"] == base_font_id:
            return item
    return None


# ---------------------------------------------------------------------------
# Custom fonts (.ttf / .otf)
# ---------------------------------------------------------------------------
def list_custom_fonts() -> list[dict[str, Any]]:
    idx = CUSTOM_FONTS_DIR / "index.json"
    out: list[dict[str, Any]] = []
    for item in _load_index(idx):
        path = _abspath(str(item.get("file") or ""))
        if not path.is_file() or path.stat().st_size < 100_000:
            continue
        font_id = str(item.get("id") or "")
        if not font_id:
            continue
        out.append(
            {
                "id": font_id,
                "name": str(item.get("name") or "自定义字体"),
                "desc": str(item.get("desc") or "本地上传 · 我的字体"),
                "file": str(path),
                "license": "用户上传，本机使用",
                "kind": "custom",
                "created_at": item.get("created_at", ""),
            }
        )
    return out


def save_custom_font(filename: str, data: bytes) -> dict[str, Any]:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in CUSTOM_FONT_EXTENSIONS:
        raise AssetError("字体文件需要是 .ttf 或 .otf。")
    if len(data) > MAX_FONT_BYTES:
        raise AssetError("字体文件超过 50 MB。")
    if len(data) < 1024:
        raise AssetError("字体文件内容是空的或已损坏。")
    try:
        probe = ImageFont.truetype(io.BytesIO(data), 48)
        family, style = probe.getname()
        has_chinese = True
        try:
            box = probe.getbbox("中")
            has_chinese = bool(box and (box[2] - box[0]) > 0 and (box[3] - box[1]) > 0)
        except Exception:
            has_chinese = False
    except Exception as exc:
        raise AssetError("这个字体文件打不开，请确认是有效的 TTF / OTF。") from exc

    CUSTOM_FONTS_DIR.mkdir(parents=True, exist_ok=True)
    CUSTOM_FONTS_DIR.mkdir(parents=True, exist_ok=True)
    font_id = "custom-" + secrets.token_hex(4)
    path = CUSTOM_FONTS_DIR / f"{font_id}{suffix}"
    path.write_bytes(data)
    display = " ".join(x for x in (family, style) if x).strip() or Path(filename).stem
    display = display[:28]
    entry = {
        "id": font_id,
        "name": display,
        "desc": "本地上传 · " + ("支持中文" if has_chinese else "中文字形可能缺失"),
        "file": _relpath(path),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    idx = CUSTOM_FONTS_DIR / "index.json"
    items = _load_index(idx)
    items.append(entry)
    _save_index(idx, items)
    _sample_font(path, FONT_SAMPLE_DIR / f"{font_id}.png")
    return {**entry, "file": str(path), "license": "用户上传，本机使用", "kind": "custom"}


def delete_custom_font(font_id: str) -> bool:
    idx = CUSTOM_FONTS_DIR / "index.json"
    items = _load_index(idx)
    keep = []
    removed = None
    for item in items:
        if item.get("id") == font_id:
            removed = item
        else:
            keep.append(item)
    if not removed:
        return False
    try:
        path = _abspath(str(removed.get("file") or ""))
        if path.is_file():
            path.unlink()
    except Exception:
        pass
    _save_index(idx, keep)
    try:
        (FONT_SAMPLE_DIR / f"{font_id}.png").unlink(missing_ok=True)
    except Exception:
        pass
    return True


# ---------------------------------------------------------------------------
# Custom paper backgrounds
# ---------------------------------------------------------------------------
def list_custom_papers() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _load_index(CUSTOM_PAPERS_DIR / "index.json"):
        path = _abspath(str(item.get("file") or ""))
        if not path.is_file():
            continue
        out.append(
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or "自定义纸张"),
                "desc": "本地上传背景",
                "file": str(path),
                "kind": "custom",
            }
        )
    return out


def save_custom_paper(filename: str, data: bytes, name: str = "") -> dict[str, Any]:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in CUSTOM_PAPER_EXTENSIONS:
        raise AssetError("纸张背景需要是 JPG、PNG、WebP 或 BMP 图片。")
    if len(data) > MAX_PAPER_BYTES:
        raise AssetError("背景图片超过 24 MB。")
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        image.load()
        image = image.convert("RGB")
    except Exception as exc:
        raise AssetError("这张背景图片打不开。") from exc
    CUSTOM_PAPERS_DIR.mkdir(parents=True, exist_ok=True)
    paper_id = "paper-" + secrets.token_hex(4)
    path = CUSTOM_PAPERS_DIR / f"{paper_id}.jpg"
    image.save(path, "JPEG", quality=93, subsampling=1)
    display = (name or Path(filename).stem or "自定义纸张").strip()[:24]
    entry = {
        "id": paper_id,
        "name": display,
        "desc": "本地上传背景",
        "file": _relpath(path),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    idx = CUSTOM_PAPERS_DIR / "index.json"
    items = _load_index(idx)
    items.append(entry)
    _save_index(idx, items)
    # Thumbnail for the paper picker.
    try:
        PAPER_THUMB_DIR.mkdir(parents=True, exist_ok=True)
        w, h = image.size
        target = A4_W_RATIO = 2480 / 3508
        if w / h > target:
            new_w = int(h * target)
            left = (w - new_w) // 2
            crop = image.crop((left, 0, left + new_w, h))
        else:
            new_h = int(w / target)
            top = (h - new_h) // 2
            crop = image.crop((0, top, w, top + new_h))
        crop = crop.crop((0, 0, crop.width, min(crop.height, int(crop.width * 0.58))))
        crop.thumbnail((360, 220), Image.Resampling.LANCZOS)
        crop.save(PAPER_THUMB_DIR / f"{paper_id}.jpg", "JPEG", quality=86)
    except Exception:
        pass
    return {**entry, "file": str(path), "kind": "custom"}


def delete_custom_paper(paper_id: str) -> bool:
    idx = CUSTOM_PAPERS_DIR / "index.json"
    items = _load_index(idx)
    keep = []
    removed = None
    for item in items:
        if item.get("id") == paper_id:
            removed = item
        else:
            keep.append(item)
    if not removed:
        return False
    try:
        path = _abspath(str(removed.get("file") or ""))
        if path.is_file():
            path.unlink()
        (PAPER_THUMB_DIR / f"{paper_id}.jpg").unlink(missing_ok=True)
    except Exception:
        pass
    _save_index(idx, keep)
    return True


# ---------------------------------------------------------------------------
# Personal handwriting fonts built from user glyphs
# ---------------------------------------------------------------------------
def list_personal_fonts() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _load_index(PERSONAL_FONTS_DIR / "index.json"):
        font_id = str(item.get("id") or "")
        base_id = str(item.get("base_font_id") or "yozai")
        base = _base_font_entry(base_id)
        if not font_id or base is None:
            continue
        glyphs_dir = _abspath(str(item.get("glyphs_dir") or ""))
        if not glyphs_dir.is_dir():
            continue
        out.append(
            {
                "id": font_id,
                "name": str(item.get("name") or "我的字迹"),
                "desc": f"我的字迹 · {int(item.get('glyph_count') or 0)} 字 · 基准：{base['name']}",
                "file": str(base["file"]),
                "license": "用户自写，本机使用",
                "kind": "personal",
                "base_font_id": base_id,
                "glyphs_dir": str(glyphs_dir),
                "glyph_count": int(item.get("glyph_count") or 0),
                "created_at": item.get("created_at", ""),
            }
        )
    return out


def _decode_data_url(value: str) -> bytes:
    text = value.strip()
    if "," in text and text.startswith("data:"):
        text = text.split(",", 1)[1]
    try:
        return base64.b64decode(text, validate=False)
    except (binascii.Error, ValueError) as exc:
        raise AssetError("有一格字迹图片无法读取。") from exc


def _normalize_glyph(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    if image.mode == "RGBA":
        # Transparent canvas from a browser: alpha channel is the ink.
        alpha = image.getchannel("A")
        if alpha.getbbox():
            mask = alpha
        else:
            gray = image.convert("L")
            mask = ImageOps.invert(gray)
    elif image.mode == "LA":
        mask = image.getchannel("A")
    else:
        gray = image.convert("L")
        # Black ink on white paper -> invert to white-on-black ink mask.
        if gray.resize((1, 1)).getpixel((0, 0)) > 128:
            mask = ImageOps.invert(gray)
        else:
            mask = gray
    bbox = mask.getbbox()
    if not bbox:
        raise AssetError("字迹是空白的，请先写一个字。")
    mask = mask.crop(bbox)
    # Pad and keep a usable resolution.
    pad = max(4, int(max(mask.size) * 0.08))
    padded = Image.new("L", (mask.width + pad * 2, mask.height + pad * 2), 0)
    padded.paste(mask, (pad, pad))
    if max(padded.size) > 512:
        padded.thumbnail((512, 512), Image.Resampling.LANCZOS)
    return padded


def get_personal_glyph(glyphs_dir: str | Path, char: str) -> Image.Image | None:
    path = Path(glyphs_dir) / f"u{ord(char):04x}.png"
    if not path.is_file():
        return None
    try:
        image = Image.open(path).convert("L")
        image.load()
        return image
    except Exception:
        return None


def _make_personal_sample(entry: dict[str, Any], base_font_path: Path) -> None:
    """Create a font-picker sample from the user's own glyphs + base fallback."""
    try:
        W, H = 250, 120
        image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        base = ImageFont.truetype(str(base_font_path), 66)
        text = "我的手写"
        # Fit five characters in the width.
        cell_w = W / max(1, len(text))
        for i, ch in enumerate(text):
            sprite = get_personal_glyph(entry["glyphs_dir"], ch)
            cx = int(cell_w * (i + 0.5))
            if sprite is not None:
                gh = 58
                gw = max(1, int(sprite.width * gh / max(1, sprite.height)))
                sprite = sprite.resize((gw, gh), Image.Resampling.LANCZOS)
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ink = Image.new("RGBA", sprite.size, (31, 45, 77, 255))
                ink.putalpha(sprite)
                layer.alpha_composite(ink, (cx - gw // 2, 28))
                image.alpha_composite(layer)
            else:
                draw.text((cx, 56), ch, font=base, fill=(31, 45, 77, 255), anchor="mm")
        try:
            small = ImageFont.truetype(str(base_font_path), 26)
            draw.text((125, 104), "100字生成我的字体", font=small, fill=(90, 98, 110, 230), anchor="mm")
        except Exception:
            pass
        FONT_SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
        image.save(FONT_SAMPLE_DIR / f"{entry['id']}.png", "PNG")
    except Exception:
        pass


def save_personal_font(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()[:24] or "我的字迹"
    base_id = str(payload.get("base_font_id") or "yozai")
    base = _base_font_entry(base_id)
    if base is None:
        raise AssetError("基准字体不存在，请选择一个已安装的字体。")
    glyphs = payload.get("glyphs") or {}
    if not isinstance(glyphs, dict) or not glyphs:
        raise AssetError("请至少写几个字，再保存为我的字体。")
    if len(glyphs) > MAX_PERSONAL_GLYPHS:
        raise AssetError("一次最多保存 400 个字。")
    clean: dict[str, Image.Image] = {}
    for ch, data_url in glyphs.items():
        if not isinstance(ch, str) or len(ch) != 1 or not ch.strip() or not isinstance(data_url, str):
            continue
        try:
            clean[ch] = _normalize_glyph(_decode_data_url(data_url))
        except AssetError:
            continue
        except Exception:
            continue
    if len(clean) < 6:
        raise AssetError("有效字迹不足 6 个，请至少写 6 个字（建议 100 字，覆盖会更完整）。")

    PERSONAL_FONTS_DIR.mkdir(parents=True, exist_ok=True)
    font_id = "personal-" + secrets.token_hex(4)
    folder = PERSONAL_FONTS_DIR / font_id
    glyph_dir = folder / "glyphs"
    glyph_dir.mkdir(parents=True, exist_ok=True)
    for ch, image in clean.items():
        image.save(glyph_dir / f"u{ord(ch):04x}.png", "PNG")
    (folder / "chars.txt").write_text("".join(sorted(clean.keys())), encoding="utf-8")
    entry = {
        "id": font_id,
        "name": name,
        "base_font_id": base_id,
        "glyphs_dir": _relpath(glyph_dir),
        "glyph_count": len(clean),
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    idx = PERSONAL_FONTS_DIR / "index.json"
    items = _load_index(idx)
    items.append(entry)
    _save_index(idx, items)
    resolved = _resolve_personal_entry(entry, base)
    if resolved:
        _make_personal_sample(resolved, Path(base["file"]))
    return resolved


def _resolve_personal_entry(item: dict[str, Any], base: dict[str, Any] | None = None) -> dict[str, Any] | None:
    base_id = str(item.get("base_font_id") or "yozai")
    base = base or _base_font_entry(base_id)
    if base is None:
        return None
    glyphs_dir = _abspath(str(item.get("glyphs_dir") or ""))
    if not glyphs_dir.is_dir():
        return None
    return {
        "id": str(item.get("id")),
        "name": str(item.get("name") or "我的字迹"),
        "desc": f"我的字迹 · {int(item.get('glyph_count') or 0)} 字 · 基准：{base['name']}",
        "file": str(base["file"]),
        "license": "用户自写，本机使用",
        "kind": "personal",
        "base_font_id": base_id,
        "glyphs_dir": str(glyphs_dir),
        "glyph_count": int(item.get("glyph_count") or 0),
        "created_at": item.get("created_at", ""),
    }


def delete_personal_font(font_id: str) -> bool:
    idx = PERSONAL_FONTS_DIR / "index.json"
    items = _load_index(idx)
    keep = []
    removed = None
    for item in items:
        if item.get("id") == font_id:
            removed = item
        else:
            keep.append(item)
    if not removed:
        return False
    try:
        folder = PERSONAL_FONTS_DIR / font_id
        if folder.is_dir():
            import shutil

            shutil.rmtree(folder)
        (FONT_SAMPLE_DIR / f"{font_id}.png").unlink(missing_ok=True)
    except Exception:
        pass
    _save_index(idx, keep)
    return True

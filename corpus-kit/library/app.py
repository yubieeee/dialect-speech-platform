#!/usr/bin/env python3
"""方言资产只读浏览台（数字图书馆）。数据在 dialect-assets/，本进程不写盘。"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import sys
from pathlib import Path

from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT.parent
sys.path.insert(0, str(ROOT))

from corpus_kit import __version__  # noqa: E402
from corpus_kit.paths import DIALECT_ASSETS, dialect_root, manifest_path  # noqa: E402
from corpus_kit.manifest import load_manifest  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
BOOK_SUFFIXES = {".pdf", ".docx"}
VIDEO_SUFFIXES = {".mp4", ".mkv", ".webm", ".mov"}
SUB_SUFFIXES = {".srt", ".vtt", ".ass"}
SERVE_SUFFIXES = IMAGE_SUFFIXES | {".pdf", ".wav", ".mp3", ".m4a", ".flac"}
TEXT_SUFFIXES = {".md", ".tsv", ".jsonl", ".json", ".txt"}

SKIP_DIRS = {
    "inbox",
    "raw",
    "wav16k",
    "lab_uploads",
    "train",
    "reports",
    "private_files",
    "mine_work",
    "crawl_dl",
    "__pycache__",
}


def _json(data, status: int = 200):
    return web.json_response(data, status=status, dumps=lambda x: json.dumps(x, ensure_ascii=False))


def _list_dialects() -> list[str]:
    if not DIALECT_ASSETS.is_dir():
        return []
    out = []
    for p in sorted(DIALECT_ASSETS.iterdir()):
        if not p.is_dir() or p.name.startswith(".") or p.name in {"kitdemo"}:
            continue
        if (p / "lexicon").is_dir() or (p / "phonology").is_dir() or (p / "manifest.jsonl").exists():
            out.append(p.name)
    return out


def _maturity(name: str, comments: list[str] | None = None) -> str:
    blob = name.lower()
    text = "\n".join(comments or []).lower()
    if "draft-strict" in blob or "status=draft-strict" in text:
        return "draft-strict"
    if "_gold" in blob or "status=gold" in text or "已终校" in text:
        return "gold"
    if "draft" in blob or "status=draft" in text:
        return "draft"
    if "待" in text and "ocr" in text:
        return "pending"
    return "note"


def _safe_rel(dialect: str, rel: str) -> Path:
    root = dialect_root(dialect).resolve()
    cleaned = rel.replace("\\", "/").lstrip("/")
    if not cleaned or ".." in Path(cleaned).parts:
        raise ValueError("非法路径")
    path = (root / cleaned).resolve()
    if path != root and root not in path.parents:
        raise ValueError("路径越界")
    return path


def _rel_of(dialect: str, path: Path) -> str:
    return str(path.relative_to(dialect_root(dialect).resolve())).replace("\\", "/")


def _file_meta(dialect: str, path: Path, comments: list[str] | None = None) -> dict:
    rel = _rel_of(dialect, path)
    return {
        "rel": rel,
        "name": path.name,
        "suffix": path.suffix.lower(),
        "bytes": path.stat().st_size if path.exists() else 0,
        "maturity": _maturity(path.name, comments),
    }


def _read_comments_and_header(path: Path) -> tuple[list[str], list[str], list[str]]:
    comments: list[str] = []
    header: list[str] = []
    data_lines: list[str] = []
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("#"):
            comments.append(line[1:].strip())
            continue
        if not header:
            header = line.split("\t")
            continue
        if line.strip():
            data_lines.append(line)
    return comments, header, data_lines


def _parse_tsv_rows(header: list[str], data_lines: list[str], q: str, offset: int, limit: int) -> tuple[list[dict], int]:
    needle = q.strip().lower()
    rows: list[dict] = []
    for line in data_lines:
        cols = line.split("\t")
        row = {header[i]: (cols[i] if i < len(cols) else "") for i in range(len(header))}
        if needle:
            hay = "\t".join(row.values()).lower()
            if needle not in hay:
                continue
        rows.append(row)
    total = len(rows)
    return rows[offset : offset + limit], total


def _parse_md_tables(text: str) -> list[dict]:
    tables: list[dict] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if "|" in lines[i] and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1]):
            header = [c.strip() for c in lines[i].strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and not lines[i].strip().startswith("#"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if cells and not re.match(r"^:?-{3,}$", cells[0]):
                    rows.append({header[j]: (cells[j] if j < len(cells) else "") for j in range(len(header))})
                i += 1
            tables.append({"header": header, "rows": rows})
            continue
        i += 1
    return tables


def _scan_folder(dialect: str, folder: str, suffixes: set[str]) -> list[dict]:
    root = dialect_root(dialect) / folder
    if not root.is_dir():
        return []
    items = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        if any(p in SKIP_DIRS for p in path.relative_to(dialect_root(dialect)).parts):
            continue
        comments = []
        rows = None
        try:
            if path.suffix.lower() == ".tsv":
                comments, _, data_lines = _read_comments_and_header(path)
                rows = len(data_lines)
            elif path.suffix.lower() == ".jsonl":
                rows = sum(1 for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip())
            elif path.suffix.lower() == ".json":
                payload = json.loads(path.read_text(encoding="utf-8"))
                rows = len(payload) if isinstance(payload, list) else 1
        except (OSError, json.JSONDecodeError):
            comments, rows = [], None
        meta = _file_meta(dialect, path, comments)
        meta["rows"] = rows
        meta["status_note"] = next((c for c in comments if c.lower().startswith("status") or "未母语" in c), "")
        items.append(meta)
    return items


def _overview(dialect: str) -> dict:
    root = dialect_root(dialect)
    lexicon = _scan_folder(dialect, "lexicon", {".tsv"})
    sentences = _scan_folder(dialect, "sentences", {".jsonl", ".json"})
    phonology = _scan_folder(dialect, "phonology", {".tsv", ".md"})
    images = _scan_folder(dialect, "image", IMAGE_SUFFIXES)
    books = _scan_folder(dialect, "book", BOOK_SUFFIXES)
    videos = _scan_folder(dialect, "video", VIDEO_SUFFIXES | SUB_SUFFIXES)
    man_path = manifest_path(dialect)
    man_n = 0
    if man_path.exists():
        try:
            man_n = len(load_manifest(man_path))
        except Exception:
            man_n = 0
    return {
        "dialect": dialect,
        "root": str(root),
        "counts": {
            "lexicon_tables": len(lexicon),
            "lexicon_rows": sum(i.get("rows") or 0 for i in lexicon),
            "sentence_files": len(sentences),
            "sentence_rows": sum(i.get("rows") or 0 for i in sentences),
            "phonology": len(phonology),
            "images": len(images),
            "books": len(books),
            "videos": len([v for v in videos if v["suffix"] in VIDEO_SUFFIXES]),
            "manifest": man_n,
        },
        "lexicon": lexicon,
        "sentences": sentences,
        "phonology": phonology,
        "images_albums": sorted({Path(i["rel"]).parts[1] if len(Path(i["rel"]).parts) > 2 else "image" for i in images}),
    }


def _catalog(dialect: str) -> dict:
    bib = dialect_root(dialect) / "sources" / "BIBLIOGRAPHY.md"
    tables = []
    text = ""
    if bib.exists():
        text = bib.read_text(encoding="utf-8")
        tables = _parse_md_tables(text)
    return {
        "bibliography": {
            "rel": "sources/BIBLIOGRAPHY.md" if bib.exists() else "",
            "exists": bib.exists(),
            "tables": tables,
        },
        "books": _scan_folder(dialect, "book", BOOK_SUFFIXES),
        "videos": _scan_folder(dialect, "video", VIDEO_SUFFIXES | SUB_SUFFIXES),
        "note": "整书与口播成片仅本机可读；受版权保护的资料不对外分发。",
    }


async def api_status(_request: web.Request):
    return _json(
        {
            "ok": True,
            "version": __version__,
            "app": "library",
            "readonly": True,
            "dialect_assets": str(DIALECT_ASSETS),
            "dialects": _list_dialects(),
        }
    )


async def api_overview(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    if not dialect:
        return _json({"ok": False, "error": "缺少 dialect"}, 400)
    try:
        return _json({"ok": True, **_overview(dialect)})
    except ValueError as exc:
        return _json({"ok": False, "error": str(exc)}, 400)


async def api_catalog(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    if not dialect:
        return _json({"ok": False, "error": "缺少 dialect"}, 400)
    try:
        return _json({"ok": True, "dialect": dialect, **_catalog(dialect)})
    except ValueError as exc:
        return _json({"ok": False, "error": str(exc)}, 400)


async def api_tsv(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    rel = request.query.get("rel", "").strip()
    q = request.query.get("q", "")
    try:
        offset = max(0, int(request.query.get("offset", "0")))
        limit = min(500, max(1, int(request.query.get("limit", "80"))))
        path = _safe_rel(dialect, rel)
    except (ValueError, TypeError) as exc:
        return _json({"ok": False, "error": str(exc)}, 400)
    if not path.is_file() or path.suffix.lower() != ".tsv":
        return _json({"ok": False, "error": "不是 TSV"}, 404)
    comments, header, data_lines = _read_comments_and_header(path)
    rows, total = _parse_tsv_rows(header, data_lines, q, offset, limit)
    return _json(
        {
            "ok": True,
            "rel": rel,
            "comments": comments,
            "header": header,
            "rows": rows,
            "total": total,
            "offset": offset,
            "limit": limit,
            "maturity": _maturity(path.name, comments),
        }
    )


async def api_jsonl(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    rel = request.query.get("rel", "").strip()
    q = request.query.get("q", "").strip().lower()
    try:
        offset = max(0, int(request.query.get("offset", "0")))
        limit = min(500, max(1, int(request.query.get("limit", "80"))))
        path = _safe_rel(dialect, rel)
    except (ValueError, TypeError) as exc:
        return _json({"ok": False, "error": str(exc)}, 400)
    if not path.is_file() or path.suffix.lower() not in {".jsonl", ".json"}:
        return _json({"ok": False, "error": "不是 JSON/JSONL"}, 404)
    text = path.read_text(encoding="utf-8")
    items: list[dict] = []
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        items = data if isinstance(data, list) else [data]
    else:
        for ln in text.splitlines():
            if not ln.strip():
                continue
            try:
                items.append(json.loads(ln))
            except json.JSONDecodeError:
                items.append({"raw": ln[:200]})
    if q:
        items = [it for it in items if q in json.dumps(it, ensure_ascii=False).lower()]
    total = len(items)
    header: list[str] = []
    for it in items[:50]:
        if isinstance(it, dict):
            for k in it:
                if k not in header:
                    header.append(k)
    comments = []
    return _json(
        {
            "ok": True,
            "rel": rel,
            "header": header,
            "rows": items[offset : offset + limit],
            "total": total,
            "offset": offset,
            "limit": limit,
            "comments": comments,
            "maturity": _maturity(path.name),
        }
    )


async def api_text(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    rel = request.query.get("rel", "").strip()
    try:
        path = _safe_rel(dialect, rel)
    except ValueError as exc:
        return _json({"ok": False, "error": str(exc)}, 400)
    if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
        return _json({"ok": False, "error": "不可读文本"}, 404)
    body = path.read_text(encoding="utf-8")
    if len(body) > 400_000:
        body = body[:400_000] + "\n…（截断）"
    return _json(
        {
            "ok": True,
            "rel": rel,
            "text": body,
            "maturity": _maturity(path.name),
        }
    )


async def api_images(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    if not dialect:
        return _json({"ok": False, "error": "缺少 dialect"}, 400)
    items = _scan_folder(dialect, "image", IMAGE_SUFFIXES)
    albums: dict[str, list[dict]] = {}
    for it in items:
        parts = Path(it["rel"]).parts
        album = parts[1] if len(parts) > 2 else "image"
        albums.setdefault(album, []).append(it)
    return _json({"ok": True, "dialect": dialect, "albums": albums})


async def api_file(request: web.Request):
    dialect = request.query.get("dialect", "").strip()
    rel = request.query.get("rel", "").strip()
    try:
        path = _safe_rel(dialect, rel)
    except ValueError as exc:
        return _json({"ok": False, "error": str(exc)}, 400)
    if not path.is_file() or path.suffix.lower() not in SERVE_SUFFIXES:
        return _json({"ok": False, "error": "不提供该类型文件"}, 404)
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return web.FileResponse(path, headers={"Content-Type": ctype, "Cache-Control": "private, max-age=60"})


async def index(_request: web.Request):
    return web.FileResponse(STATIC / "index.html")


def create_app() -> web.Application:
    app = web.Application(client_max_size=32 * 1024 * 1024)
    app.router.add_get("/", index)
    app.router.add_static("/static/", STATIC)
    app.router.add_get("/api/status", api_status)
    app.router.add_get("/api/overview", api_overview)
    app.router.add_get("/api/catalog", api_catalog)
    app.router.add_get("/api/tsv", api_tsv)
    app.router.add_get("/api/jsonl", api_jsonl)
    app.router.add_get("/api/text", api_text)
    app.router.add_get("/api/images", api_images)
    app.router.add_get("/api/file", api_file)
    return app


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="dialect-assets 只读图书馆")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7871)
    args = p.parse_args(argv)
    print(f"corpus-kit library {__version__} (readonly)")
    print(f"dialect-assets: {DIALECT_ASSETS}")
    print(f"open http://{args.host}:{args.port}")
    web.run_app(create_app(), host=args.host, port=args.port, print=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

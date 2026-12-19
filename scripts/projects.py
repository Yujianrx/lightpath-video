"""Inspect local project sources and import data into a private editable copy.

This module uses the standard library only. It never adds a project to sys.path,
imports a bundled engine, invokes a shell, or interprets project Python files.
"""
import hashlib
import json
from pathlib import Path
import re
import stat
import tempfile
import unicodedata
import zipfile
import zlib


MiB = 1024 * 1024
MAX_FILES = 4096
MAX_ARCHIVE = 512 * MiB
MAX_EXPANDED = 1024 * MiB
MAX_FILE = 256 * MiB
MAX_SPEC = 8 * MiB
MARKER = ".lightpath-import.json"
ART_NOTE = ("该工程包含自绘画面。导入时不会运行工程里的 art.py。"
            "请单独审阅源文件和所需素材，确认可信后才能运行自绘镜头。")
DATA_TYPES = {
    ".json", ".srt", ".vtt", ".txt", ".md", ".csv",
    ".wav", ".mp3", ".m4a", ".ogg", ".aac", ".flac", ".opus",
    ".png", ".gif", ".jpg", ".jpeg", ".webp", ".bmp", ".avif", ".mp4",
}
SKIP_DIRS = {"engine", "scripts", "__pycache__", "__macosx", "node_modules"}
DEVICE = re.compile(r"^(?:CON|AUX|PRN|NUL|CONIN\$|CONOUT\$|COM[0-9¹²³]|LPT[0-9¹²³])$", re.I)


def _plain(p):
    """Do not follow dangling links or Windows junctions."""
    try:
        info = p.lstat()
    except FileNotFoundError:
        return False
    if (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("不支持符号链接或目录联接，请选择原始文件或目录。")
    if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
        raise ValueError("请选择普通文件或目录。")
    return True


def _json_file(p, limit=MAX_SPEC):
    if not _plain(p) or not p.is_file():
        raise ValueError(f"缺少 {p.name}，请检查工程是否完整。")
    if p.stat().st_size > limit:
        raise ValueError(f"{p.name} 过大，请缩小分镜数据。")
    try:
        obj = json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError) as e:
        raise ValueError(f"{p.name} 需要有效的 UTF-8 JSON。") from e
    if not isinstance(obj, dict):
        raise ValueError(f"{p.name} 需要一个 JSON 对象。")
    return obj


def _project(root):
    if not _plain(root) or not root.is_dir():
        raise ValueError("未找到可编辑的工程目录。")
    spec = _json_file(root / "episode.json")
    if not isinstance(spec.get("scenes"), list) or not spec["scenes"]:
        raise ValueError("episode.json 中没有可编辑的镜头。")
    return root.resolve()


def import_notice(root):
    root = Path(root)
    if _plain(root / MARKER) and _json_file(root / MARKER, 4096).get("custom_art"):
        return ART_NOTE
    return ART_NOTE if (root / "art.py").is_file() else ""


def _parts(info):
    original = info.orig_filename
    if ("\x00" in original or "\\" in original or len(original) > 240 or
            info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
        raise ValueError("工程包含非法路径、加密内容或不支持的压缩格式。")
    directory = info.is_dir()
    parts = tuple(original.removesuffix("/").split("/"))
    if len(parts) > 24:
        raise ValueError("工程目录过深。")
    for part in parts:
        device_name = part.partition(".")[0].rstrip()
        if (not part or part in (".", "..") or part.endswith((" ", ".")) or
                len(part.encode("utf-8")) > 255 or DEVICE.fullmatch(device_name) or
                re.search(r'[\x00-\x1f<>:"|?*]', part)):
            raise ValueError("工程包含不安全或跨平台不兼容的文件名。")
    mode = stat.S_IFMT(info.external_attr >> 16)
    if (mode not in (0, stat.S_IFDIR if directory else stat.S_IFREG)
            or info.external_attr & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or directory and info.file_size):
        raise ValueError("工程包含链接或特殊文件。")
    return parts


def _index(z):
    """Validate the entire namespace before writing even the first file."""
    if len(z.infolist()) > MAX_FILES:
        raise ValueError("工程文件数量超过限制。")
    total, entries, names, candidates = 0, [], {}, []
    for info in z.infolist():
        parts = _parts(info)
        lower = tuple(unicodedata.normalize("NFC", p).casefold() for p in parts)
        total += info.file_size
        if info.file_size > MAX_FILE or total > MAX_EXPANDED:
            raise ValueError("工程解压后的体积超过限制。")
        for i in range(1, len(parts)+1):
            key, exact = lower[:i], parts[:i]
            leaf = i == len(parts)
            directory = not leaf or info.is_dir()
            prior = names.get(key)
            if prior and (prior[:2] != (exact, directory) or leaf and prior[2]):
                raise ValueError("工程内有重名、大小写冲突或文件与目录冲突。")
            if not prior or leaf:
                names[key] = (exact, directory, leaf)
        if info.is_dir() or any(k in SKIP_DIRS for k in lower[:-1]):
            continue
        if lower[-1] == "episode.json":
            if info.file_size > MAX_SPEC:
                raise ValueError("episode.json 过大。")
            candidates.append(parts[:-1])
        entries.append((info,parts))
    if len(candidates) != 1:
        raise ValueError("每个工程包应当只包含一个主分镜 episode.json。")
    return candidates[0], entries


def _extract(z, root):
    prefix, entries = _index(z)
    custom = False
    total = 0
    for info, parts in entries:
        if parts[:len(prefix)] != prefix:
            continue
        rel = parts[len(prefix):]
        if not rel:
            continue
        if len(rel) == 1 and rel[0].casefold() == "art.py":
            custom = True
        if (any(p.startswith(".") and p != ".voice-cache" for p in rel) or
                Path(rel[-1]).suffix.lower() not in DATA_TYPES):
            continue
        if rel[-1].casefold() == "episode.json":
            rel = ("episode.json",)
        dest = root.joinpath(*rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.resolve() != dest or not dest.is_relative_to(root):
            raise ValueError("工程中的路径与已导入的文件冲突。")
        written = 0
        with z.open(info) as src, dest.open("xb") as dst:
            while block := src.read(MiB):
                written += len(block)
                total += len(block)
                if written > min(MAX_FILE,info.file_size) or total > MAX_EXPANDED:
                    raise ValueError("解压内容超过允许大小。")
                dst.write(block)
        if written != info.file_size:
            raise ValueError("工程文件不完整。")
    _project(root)
    return custom


def _pair_check(dest, movie):
    """A new export carries the movie hash. Never silently open another cut."""
    if movie is None:
        return dest
    ref = dest / "reference"
    if not _plain(ref):
        return dest
    edition = ref / "edition.json"
    if not _plain(edition):
        return dest
    record = _json_file(edition)
    files = record.get("files", {})
    if not isinstance(files, dict):
        raise ValueError("配套工程清单损坏，请直接打开原工程。")
    expected = files.get("episode.mp4")
    if expected:
        with movie.open("rb") as stream:
            actual = hashlib.file_digest(stream,"sha256").hexdigest()
        if actual != expected:
            raise ValueError("这份 MP4 与同目录的工程版本不符，请直接选择需要编辑的工程。")
    return dest


def _existing(dest, digest):
    if not _plain(dest):
        return None
    if not dest.is_dir() or not _plain(dest / MARKER):
        raise ValueError("导入位置已被占用，未覆盖现有文件。")
    meta = _json_file(dest / MARKER, 4096)
    if meta.get("sha256") != digest:
        raise ValueError("导入记录与工程包不一致，未覆盖本地修改。")
    # Edits are expected. Never compare the current episode to the old ZIP.
    return _project(dest)


def _import(path, library, movie=None):
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError("工程包超过 512 MiB，请移除不必要的素材。")
    _plain(library)
    library.mkdir(parents=True, exist_ok=True)
    library = library.resolve()
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream,"sha256").hexdigest()
        dest = library / ("导入-" + digest[:24])
        existing = _existing(dest, digest)
        if existing is not None:
            return _pair_check(existing, movie)
        stream.seek(0)
        with tempfile.TemporaryDirectory(dir=library, prefix=".import-") as staging:
            root = Path(staging).resolve() / "data"
            root.mkdir()
            try:
                with zipfile.ZipFile(stream) as z:
                    custom = _extract(z,root)
                    _pair_check(root,movie)
            except (zipfile.BadZipFile, zlib.error, EOFError, UnicodeError, NotImplementedError) as exc:
                raise ValueError("无法读取工程包，请检查文件是否完整。") from exc
            meta = {"sha256":digest, "custom_art":custom}
            with (root / MARKER).open("x",encoding="utf8") as f:
                json.dump(meta,f)
            # Another window may have imported the same package in parallel.
            try:
                root.rename(dest)
            except OSError:
                existing = _existing(dest,digest)
                if existing is not None:
                    return existing
                raise
    return dest


def _sidecar(movie):
    for base in (movie.stem, movie.stem+"-可编辑工程", "project"):
        for ext in (".lightpath",".zip"):
            candidate = movie.with_name(base + ext)
            if _plain(candidate) and candidate.is_file():
                return candidate
    raise ValueError("这份 MP4 旁边没有配套工程。请打开原始 .lightpath 文件、project.zip 或含 episode.json 的工程目录。单独的视频无法还原分镜。")


def open_source(path, library):
    """Return an absolute project directory; use only the installed renderer."""
    source = Path(path).expanduser().absolute()
    if not _plain(source):
        raise FileNotFoundError(f"找不到工程文件 {source}")
    if source.is_dir():
        return _project(source)
    if source.name.casefold() == "episode.json":
        return _project(source.parent)
    movie = None
    if source.suffix.lower() == ".mp4":
        movie = source
        source = _sidecar(source)
    if source.suffix.lower() in (".lightpath",".zip"):
        return _import(source,Path(library).expanduser().absolute(),movie)
    raise ValueError("请选择 .lightpath、工程 ZIP、episode.json、工程目录或带配套工程的 MP4。")

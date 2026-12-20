"""Find completed Lightpath cuts in local, explicitly selected workspace roots.

Check the edition manifest. Pre-manifest cuts must match a local render,
the source storyboard, timing file and any original art byte for byte.
No app history or project code is executed for discovery.
"""
from collections import deque
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import zipfile
import zlib

import projects


_DAY = re.compile(r"\d{4}-\d\d-\d\d")
_SKIP = {"node_modules", "__pycache__", "site-packages", "cache", "deps", "runtime",
         "engine", "venv", "dist", "build", "assets", "docs", "scripts", "tests",
         "reference", "webview", "payload", "tmp", "temp", "shots", "covers",
         "rough", "inspection", "previous", "audition", "blindtest", "pilot",
         "flowtest", "test_cli", "qa"}
_SCRATCH = re.compile(r"(?:^|[-_])(?:qa\d*|tmp|temp|cache|backup)$")
_BAD = (OSError, ValueError, OverflowError, RecursionError, zipfile.BadZipFile,
        NotImplementedError, EOFError, zlib.error)


def _local(path):
    """Check all components before opening anything, including Windows junctions."""
    p = Path(path).absolute()
    if p.anchor.startswith("\\\\") or ".." in p.parts:
        raise ValueError("请选择本机原始文件。")
    for part in (*reversed(p.parents), p):
        if not projects._plain(part):
            raise FileNotFoundError(p.name)
    return p


def _children(folder):
    dirs, files = [], {}
    try:
        with os.scandir(folder) as children:
            for index, e in enumerate(children):
                if index >= 2048:
                    break
                name = e.name.casefold()
                if name.startswith(".") or name in _SKIP or _SCRATCH.search(name):
                    continue
                try:
                    if e.is_symlink() or (os.name == "nt" and
                            e.stat(follow_symlinks=False).st_file_attributes &
                            stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        dirs.append(Path(e.path))
                    elif e.is_file(follow_symlinks=False):
                        files[name] = Path(e.path)
                except OSError:
                    continue
    except OSError:
        pass
    return dirs, files


def _workspaces(roots):
    seen = set()
    for raw in roots:
        try:
            root = _local(raw)
        except _BAD:
            continue
        if root == Path(root.anchor) or root.name.startswith("."):
            continue
        dirs, _ = _children(root)
        # A workspace itself, a container of workspaces, or Codex/YYYY-MM-DD/...
        candidates = [root]
        for child in sorted(dirs, reverse=True):
            if _DAY.fullmatch(child.name):
                candidates.extend(_children(child)[0])
            elif child.name.casefold() not in ("work", "outputs"):
                candidates.append(child)
        for workspace in candidates:
            if workspace in seen:
                continue
            try:
                areas = [workspace/k for k in ("work", "outputs")
                         if projects._plain(workspace/k) and (workspace/k).is_dir()]
            except _BAD:
                continue
            if areas:
                seen.add(workspace)
                yield workspace, areas
            if len(seen) >= 128:
                return


def _candidates(areas):
    """Bound descent to generated work and deliveries. Do not walk the drive."""
    todo = deque((area, area.name == "outputs", 0) for area in areas)
    projects_found, movies, legacy = [], [], []
    for _ in range(600):
        if not todo:
            break
        folder, output, depth = todo.popleft()
        dirs, files = _children(folder)
        if output:
            movies.extend(p for n,p in files.items() if n.endswith(".mp4"))
            for name, p in files.items():
                if name.endswith(".lightpath") or (name.endswith(".zip") and
                        (name == "project.zip" or name.endswith("-可编辑工程.zip")
                         or name[:-4]+".mp4" in files)):
                    projects_found.append(p)
        elif folder.name.lower() == "render":
            archive = files.get("project.lightpath") or files.get("project.zip")
            if archive:
                projects_found.append(archive)
            elif "lightpath.mp4" in files and "timing.json" in files:
                legacy.append(folder.parent)
            continue
        if depth < (4 if output else 7):
            todo.extend((child,output,depth+1) for child in dirs
                        if child.name.casefold() not in ("work", "checks"))
    return projects_found, movies, legacy[:128]


def _catalog(archive,legacy=(),hash_movie=None):
    if archive.stat().st_size > projects.MAX_ARCHIVE:
        raise ValueError("工程文件太大。")
    with zipfile.ZipFile(archive) as z:
        prefix, entries = projects._index(z)
        by_name = {parts[len(prefix):]:info for info,parts in entries
                   if parts[:len(prefix)] == prefix}

        def data(*parts):
            item = by_name.get(parts)
            if not item or item.file_size > projects.MAX_SPEC:
                return {}
            obj = json.loads(z.read(item).decode("utf-8-sig"))
            return obj if isinstance(obj,dict) else {}

        manifest = data("reference", "edition.json").get("files")
        digest = manifest.get("episode.mp4") if isinstance(manifest,dict) else None
        source=None
        if ("reference","edition.json") not in by_name and legacy:
            checks={("episode.json",):"episode.json", ("reference","timing.json"):"render/timing.json"}
            if ("art.py",) in by_name:checks[("art.py",)]="art.py"
            expected={}
            for key,rel in checks.items():
                item=by_name.get(key)
                if not item or not 0<item.file_size<=projects.MAX_SPEC:raise ValueError("旧版工程不完整。")
                expected[rel]=(item.file_size,hashlib.sha256(z.read(item)).hexdigest())
            for candidate in legacy:
                try:
                    if ("art.py" in expected)!=projects._plain(candidate/"art.py"):continue
                    if not all(_local(candidate/k).stat().st_size==n and _digest(candidate/k)==sha
                               for k,(n,sha) in expected.items()):continue
                    rendered=_local(candidate/"render/lightpath.mp4")
                    if not rendered.is_file() or not 0<rendered.stat().st_size<=projects.MAX_EXPANDED:continue
                except _BAD:continue
                if source is not None:raise ValueError("旧版分镜与多个工程重合。")
                source=candidate
                digest=hash_movie(rendered)
        if not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest):
            raise ValueError("缺少对应视频的完整校验值。")
        spec = data("episode.json")
        if not isinstance(spec.get("scenes"),list) or not spec["scenes"]:
            raise ValueError("工程中没有镜头。")
        title = spec.get("title")
        if not isinstance(title,str) or "{{" in title:
            title = data("reference","timing.json").get("title")
        custom = any(len(p)==1 and p[0].casefold()=="art.py" for p in by_name)
        return digest, title if isinstance(title,str) else "", custom,source


def _reported_movie(workspace, source):
    try:
        report = _local(source/"checks"/"report.json")
        files = projects._json_file(report).get("files")
        if isinstance(files,dict) and isinstance(files.get("episode.mp4"),str):
            p = Path(files["episode.mp4"])
            if (p.suffix.lower()==".mp4" and p.is_absolute() and
                    any(p.is_relative_to(workspace/base) for base in ("outputs","work")) and
                    ".." not in p.parts):
                return _local(p)
    except _BAD:
        pass


def _digest(p):
    with _local(p).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def _search(roots, requested=None):
    wanted = _digest(requested) if requested else None
    rows, conflicts, hashes = {}, set(), {}
    budget = 2 * 1024 * projects.MiB

    def digest(p):
        nonlocal budget
        if p not in hashes:
            size = p.stat().st_size
            if size > budget:
                return None
            budget -= size
            hashes[p] = _digest(p)
        return hashes[p]

    for workspace, areas in _workspaces(roots):
        archives, movies, legacy = _candidates(areas)
        for archive in archives[:128]:
            try:
                cut, title, custom, old_source = _catalog(_local(archive),legacy,digest)
                if wanted is not None and cut != wanted:
                    continue
                render = archive.parent
                original = archive.is_relative_to(workspace/"work")
                source = old_source or (render.parent if original else None)
                while source and source.name.lower() in ("portrait","qwen3","indextts25"):
                    source = source.parent
                if requested:
                    movie = requested
                else:
                    staged = render/"episode.mp4" if original else None
                    reported = _reported_movie(workspace, source) if source else None
                    # Prefer the user-facing MP4 even after a rename. Cache each
                    # delivery's content ID once during this scan only.
                    order = [*movies, reported, staged]
                    movie = None
                    for p in order:
                        try:
                            if p and digest(p) == cut:
                                movie = p
                                break
                        except _BAD:
                            continue
                    if not movie:
                        continue
                key = digest(archive)
                if not key:
                    conflicts.add(cut)
                    continue
                old = rows.get(cut)
                if old:
                    prior = old[1]
                    if prior["project_sha256"] != key or Path(prior["workspace"]) != workspace:
                        conflicts.add(cut)
                    if prior["source"] or not original:
                        continue
                stamp = movie.stat().st_mtime
                date = datetime.fromtimestamp(stamp).strftime("%m/%d %H:%M")
                if movie.stem.lower() != "episode" or not title:
                    title = movie.stem
                rows[cut] = stamp, dict(title=title[:150], date=date, path=str(movie),
                    project=str(archive), workspace=str(workspace), source=str(source or ""),
                    custom=custom, sha256=cut, project_sha256=key,legacy=bool(old_source))
            except _BAD:
                # An inaccessible or broken export must not hide unrelated videos.
                continue
    return [row for _,row in sorted(rows.values(),key=lambda pair:pair[0],reverse=True)
            if row["sha256"] not in conflicts]


def discover(roots):
    """Newest verified movies first, collapsing duplicate exports."""
    return _search(roots)


def resolve(movie, roots):
    """Locate an exact cut even if the user moved or renamed the MP4."""
    try:
        movie = _local(movie)
        if movie.suffix.lower() == ".mp4" and movie.is_file():
            matches = _search(roots,movie)
            if len(matches)==1:
                return matches[0]
    except _BAD:
        pass
    return None


def open_match(row, library):
    """Check for changed inputs and let projects import a data-only copy."""
    movie, archive = _local(row["path"]), _local(row["project"])
    legacy=[_local(row["source"])] if row.get("legacy") else []
    if (movie.suffix.lower()!=".mp4" or archive.suffix.lower() not in (".zip",".lightpath")
            or _digest(movie)!=row["sha256"] or _digest(archive)!=row["project_sha256"]
            or _catalog(archive,legacy,_digest)[0]!=row["sha256"]):
        raise ValueError("视频或配套工程已变化，请刷新成片列表。")
    result = projects._import(archive,Path(library).absolute(),movie)
    if projects._json_file(result/projects.MARKER,4096).get("sha256") != row["project_sha256"]:
        raise ValueError("导入时工程发生变化，请刷新成片列表。")
    return result

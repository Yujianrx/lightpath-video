"""Exercise the local director index without touching a real Codex installation."""
import hashlib
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import film_library
import projects


class FilmLibrary(unittest.TestCase):
    def test_pre_manifest_requires_matching_spec_art_timing_and_movie(self):
        dest=self.workspace/"outputs"
        movie=self.deliver(dest/"另起的片名.mp4")
        archive=dest/"旧工程-可编辑工程.zip"
        render=self.story/"render"
        render.mkdir(parents=True)
        files={"episode.json":b'{"scenes":[{"chapter":"ok"}]}',
               "art.py":b"raise Exception('never run')",
               "render/timing.json":b'{"frames":123}'}
        with zipfile.ZipFile(archive,"w") as z:
            for k,v in files.items():
                z.writestr("old/"+k.replace("render/","reference/"),v)
                (self.story/k).write_bytes(v)
        (render/"lightpath.mp4").write_bytes(self.default)
        row,=film_library.discover([self.codex])
        self.assertTrue(row['legacy'])
        self.assertEqual(row['path'],str(movie))
        self.assertEqual(row['source'],str(self.story))
        self.assertEqual(row,film_library.resolve(movie,[self.codex]))
        self.assertFalse((film_library.open_match(row,self.shelf)/"art.py").exists())
        for k,v in {**files,"render/lightpath.mp4":self.default}.items():
            (self.story/k).write_bytes(b'wrong version')
            self.assertEqual(film_library.discover([self.codex]),[])
            with self.assertRaises(ValueError):film_library.open_match(row,self.shelf)
            (self.story/k).write_bytes(v)
        shutil.copytree(self.story, self.story.parent / "duplicate")
        self.assertEqual(film_library.discover([self.codex]),[])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.codex = self.root / "Codex"
        self.workspace = self.codex / "2026-03-12" / "咖啡 视频"
        self.story = self.workspace / "work" / "upgrade" / "dialogue"
        self.shelf = self.root / "剪辑"
        self.default = b"original movie"

    def export(self, project=None, name="原始片名", movie=None, custom=False, folder="render"):
        project = project or self.story
        movie = movie or self.default
        render = project / folder
        render.mkdir(parents=True, exist_ok=True)
        archive = render / "project.lightpath"
        spec = json.dumps({"title":name,"scenes":[{"chapter":"结论","lines":["再卖五杯。"]}]})
        manifest = {"files":{"episode.mp4":hashlib.sha256(movie).hexdigest()}}
        (project / "episode.json").write_text(spec, encoding="utf-8")
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("episode.json",spec)
            z.writestr("reference/edition.json",json.dumps(manifest))
            if custom:
                z.writestr("art.py","raise RuntimeError('never execute me')")
                z.writestr("engine/renderer.py","raise RuntimeError('never execute me')")
        (render/"episode.mp4").write_bytes(movie)
        return archive

    def deliver(self, path, movie=None):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(movie or self.default)
        return path

    def test_all_three_root_shapes_and_renamed_movie(self):
        archive = self.export(custom=True)
        movie = self.deliver(self.workspace/"outputs"/"成片"/"改过名.mp4")
        other = self.deliver(self.workspace/"outputs"/"同名"/"改过名.mp4", b"second version")
        for roots in ([self.codex], [self.workspace.parent], [self.workspace],
                      [self.codex, self.workspace]):
            with self.subTest(roots=roots):
                row, = film_library.discover(roots)
                self.assertEqual(row["path"], str(movie))
                self.assertEqual(row["project"], str(archive))
                self.assertEqual(row["workspace"], str(self.workspace))
                self.assertEqual(row["source"], str(self.story))
                self.assertTrue(row["custom"])
                self.assertEqual(film_library.resolve(movie, roots), row)
                self.assertIsNone(film_library.resolve(other, roots))
        external = self.deliver(self.root/"选中的副本.mp4")
        row = film_library.resolve(external, [self.codex])
        self.assertEqual(row["path"], str(external))
        dest = film_library.open_match(row, self.shelf)
        self.assertTrue(dest.is_relative_to(self.shelf))
        self.assertFalse((dest/"art.py").exists())
        self.assertFalse((dest/"engine").exists())
        self.assertTrue(projects.import_notice(dest))
        edit = '{"title":"本地编辑","scenes":[{}]}'
        (dest/"episode.json").write_text(edit,encoding="utf8")
        self.assertEqual(film_library.open_match(row, self.shelf),dest)
        self.assertEqual((dest/"episode.json").read_text(encoding="utf8"),edit)

    def test_report_can_point_to_internal_delivery_even_if_render_movie_is_gone(self):
        archive = self.export(folder="qwen3/portrait/render")
        (archive.parent/"episode.mp4").unlink()
        copy = self.deliver(self.workspace/"work"/"exports"/"成片.mp4")
        report = self.story/"checks"/"report.json"
        report.parent.mkdir()
        report.write_text(json.dumps({"files":{"episode.mp4":str(copy)}}),encoding="utf8")
        row, = film_library.discover([self.codex])
        self.assertEqual(row["source"], str(self.story))
        self.assertEqual(row["path"], str(copy))
        for other in (self.deliver(self.root/"外部.mp4"), self.deliver(copy,b"mismatch")):
            report.write_text(json.dumps({"files":{"episode.mp4":str(other)}}),encoding="utf8")
            self.assertEqual(film_library.discover([self.codex]), [])

    def test_render_only_and_moved_archive_only(self):
        archive = self.export()
        self.assertEqual(film_library.discover([self.codex])[0]["path"],
                         str(archive.parent/"episode.mp4"))
        output = self.deliver(self.workspace/"outputs"/"新版.mp4")
        twin = output.with_suffix(".lightpath")
        shutil.copyfile(archive,twin)
        row, = film_library.discover([self.codex])
        self.assertEqual(row["project"], str(archive))
        archive.unlink()
        row, = film_library.discover([self.codex])
        self.assertEqual(row["source"], "")
        self.assertEqual(row["project"], str(twin))

    def test_duplicate_cut_cannot_choose_a_different_project(self):
        first = self.export()
        original = first.parent/"episode.mp4"
        self.export(self.story.parent/"other",name="另一份稿")
        self.assertEqual(film_library.discover([self.codex]),[])
        self.assertIsNone(film_library.resolve(original, [self.codex]))

    def test_changed_video_and_replaced_project_are_rejected(self):
        archive = self.export()
        row, = film_library.discover([self.codex])
        movie = archive.parent/"episode.mp4"
        movie.write_bytes(b"x"*len(self.default))
        self.assertEqual(film_library.discover([self.codex]), [])
        with self.assertRaises(ValueError):
            film_library.open_match(row,self.shelf)
        self.export(name="内容已更换")
        with self.assertRaises(ValueError):
            film_library.open_match(row,self.shelf)
        self.assertFalse(self.shelf.exists())

    def test_invalid_report_archive_or_hidden_trees_are_not_used(self):
        for directory in ("node_modules", ".codex", ".voice-cache", "build"):
            self.export(self.workspace/"work"/directory/"copy")
        p = self.export()
        for entry in ("reference/edition.json","../traversal"):
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("episode.json",'{"scenes":[{}]}')
                z.writestr(entry,'{"files":{"episode.mp4":"not-a-digest"}}')
            self.assertEqual(film_library.discover([self.codex]), [])
        p.write_bytes(b"not an archive")
        self.assertEqual(film_library.discover([self.codex]), [])
        self.assertFalse((self.root/"traversal").exists())

    def test_reparse_point_ancestor_rejected_without_admin_rights(self):
        self.export()
        row, = film_library.discover([self.codex])
        lstat = Path.lstat

        def junction(path):
            if path == self.story:
                return SimpleNamespace(st_mode=stat.S_IFDIR,
                                       st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return lstat(path)

        with patch.object(Path, "lstat", junction):
            self.assertEqual(film_library.discover([self.codex]), [])
            self.assertIsNone(film_library.resolve(row["path"], [self.codex]))
            with self.assertRaises(ValueError):
                film_library.open_match(row, self.shelf)
        self.assertFalse(self.shelf.exists())

    def test_director_generated_workspace_under_undated_root(self):
        director = self.root/"光迹工程"/"Codex"
        workspace = director/"视频-续改"
        story = workspace/"work"/"director-001"
        self.export(story)
        row, = film_library.discover([director])
        self.assertEqual(row["workspace"], str(workspace))
        self.assertEqual(row["source"], str(story))


if __name__ == "__main__":
    unittest.main()

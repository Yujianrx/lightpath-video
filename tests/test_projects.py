"""Local project round trips. Fixtures contain no executable engine."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import delivery
import projects


def story(title="测试"):
    return {"title":title,"scenes":[{"chapter":"演示","headline":"试算",
            "view":"focus","lines":["你好。"]}]}


class LocalProjects(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.shelf=self.base/"工程库"
        self.file=self.base/"样例.lightpath"

    def make(self,prefix="",entries=(),title="测试"):
        with zipfile.ZipFile(self.file,"w") as z:
            z.writestr(prefix+"episode.json",json.dumps(story(title)))
            for name,data in entries:
                z.writestr(name,data)
        return self.file

    def open(self,p=None):
        return projects.open_source(p or self.file,self.shelf)

    def test_wrapped_zip_skips_scripts_and_metadata(self):
        self.make("项目/示例/",[
            ("项目/示例/engine/scripts/studio.py","skip"),
            ("项目/示例/engine/assets/demo/episode.json","skip"),
            ("项目/示例/art.py","skip"),("项目/示例/build.cmd","skip"),
            ("项目/示例/sound/01.wav",b"sample"),
            ("项目/示例/.voice-cache/recordings.json","{}"),
            ("项目/示例/trigger.html","skip"),("项目/示例/engine/font.ttf","skip"),
            ("项目/示例/.lightpath-import.json","invalid marker"),
            ("项目/示例/.history/data.json","skip"),
            ("other unrelated folder/readme.txt","outside")])
        dest=self.open()
        self.assertTrue(dest.is_absolute())
        self.assertEqual((dest/"sound/01.wav").read_bytes(),b"sample")
        self.assertTrue((dest/".voice-cache/recordings.json").exists())
        self.assertIn("art.py",projects.import_notice(dest))
        for n in ("art.py","engine","build.cmd","other unrelated folder",".history","trigger.html"):
            self.assertFalse((dest/n).exists())

    def test_content_reopen_keeps_edits_even_if_renamed(self):
        self.make()
        dest=self.open()
        self.assertFalse(projects.import_notice(dest))
        other=self.base/"another name.zip"
        shutil.copyfile(self.file,other)
        edits=json.dumps(story("本地修改"))
        (dest/"episode.json").write_text(edits,encoding="utf8")
        self.assertEqual(self.open(other),dest)
        self.assertEqual(self.open(dest),dest)
        self.assertEqual(self.open(dest/"episode.json"),dest)
        self.assertEqual((dest/"episode.json").read_text(encoding="utf8"),edits)
        self.make(title="原文件名相同，新内容")
        self.assertNotEqual(self.open(),dest)

    def test_conflicting_import_never_overwrites(self):
        self.make()
        dest=self.open()
        (dest/projects.MARKER).write_text('{"sha256":"other"}',encoding="utf8")
        with self.assertRaisesRegex(ValueError,"不一致"):
            self.open()
        self.assertEqual(json.loads((dest/projects.MARKER).read_text(encoding="utf8"))["sha256"],"other")

    def test_no_mp4_decompilation(self):
        movie=self.base/"样例.mp4"
        movie.write_bytes(b"movie")
        with self.assertRaisesRegex(ValueError,"无法还原"):
            self.open(movie)
        self.make()
        self.assertEqual(self.open(movie),self.open())
        self.make(entries=[("reference/edition.json",'{"files":{"episode.mp4":"wrong"}}')])
        with self.assertRaisesRegex(ValueError,"不符"):
            self.open(movie)

    def test_invalid_inputs(self):
        self.file.write_bytes(b"broken archive")
        with self.assertRaises(ValueError):
            self.open()
        for files in [[],[("A/episode.json","{}"),("B/episode.json","{}")],
                      [("episode.json","{}")],[("episode.json","invalid")]]:
            with zipfile.ZipFile(self.file,"w") as z:
                for name,text in files:
                    z.writestr(name,text)
            with self.assertRaises(ValueError):
                self.open()
        self.assertEqual(list(self.shelf.iterdir()),[])

    def test_invalid_names_and_paths(self):
        for name in ("../unsafe.txt","/bad.txt","C:/outside.txt","dir/../bad.txt",
                     "..\\b.png","report.json:stream","NUL.wav","aux /a.wav",
                     "PRN","bad?/f.png","../engine/r.py","odd./x","a//b","./file"):
            with self.subTest(name=name):
                self.make(entries=[(name,"not a file")])
                with self.assertRaises(ValueError):
                    self.open()
        self.assertEqual(list(self.shelf.iterdir()),[])

    def test_conflicts_and_archive_links(self):
        # The Windows ZipFile writer itself normalizes backslashes.
        # Here we check the original central-directory names directly.
        for invalid in ("a\\b.png","x\x00.png"):
            with self.assertRaises(ValueError):
                projects._parts(zipfile.ZipInfo(invalid))
        link=zipfile.ZipInfo("linked.png")
        link.create_system=3
        link.external_attr=(stat.S_IFLNK|0o777)<<16
        for entries in [
            [("a.json","1"),("A.json","2")], [("É/a","0"),("E\u0301/b","0")],
            [("a","1"),("a/b.wav","2")],[("a/b.wav","2"),("a","1")],
            [("EPISODE.JSON","1")], [(link,"episode.json")]]:
            with self.subTest(entries=entries):
                self.make(entries=entries)
                with self.assertRaises(ValueError):
                    self.open()
        self.assertEqual(list(self.shelf.iterdir()),[])

    def test_file_limits(self):
        self.make(entries=[("file.wav",b"x"*1000)])
        for key,limit in [("MAX_FILES",1),("MAX_ARCHIVE",50),("MAX_EXPANDED",1024),
                          ("MAX_SPEC",10),("MAX_FILE",700)]:
            with self.subTest(key=key),patch.object(projects,key,limit),self.assertRaises(ValueError):
                self.open()

    def test_duplicate_formats_and_reopen_from_movie(self):
        project=self.base/"project"
        out=project/"render"
        (out/"covers").mkdir(parents=True)
        for f in delivery.FINALS:
            (out/f).write_bytes(b"test")
        engine=self.base/"test-engine"
        (engine/"assets").mkdir(parents=True)
        (engine/"scripts").mkdir()
        (engine/"scripts/studio.py").write_text("placeholder")
        spec=story()
        spec["scenes"][0]["lines"]=[{"text":"你好","audio":"hello.wav"}]
        sound=project/"hello.wav"
        sound.write_bytes(b"recording")
        index={"version":1,"files":{"hello.wav":delivery.checksum(sound)},
               "lines":[{"scene":1,"line":1,"engine":"recording","files":["hello.wav"]}]}
        (out/"recordings.json").write_text(json.dumps(index),encoding="utf8")
        with patch.object(delivery,"ROOT",engine),redirect_stdout(io.StringIO()):
            delivery.seal(project,out,spec,spec,False)
            delivery.package(project,out,spec,spec)
            archive=out/"project.zip"
            native=out/"project.lightpath"
            self.assertEqual(archive.read_bytes(),native.read_bytes())
            with zipfile.ZipFile(native) as z:
                self.assertIn("engine/scripts/studio.py",z.namelist())
            dest=self.open(native)
            self.assertEqual(dest,self.open(archive))
            self.assertEqual(dest,self.open(out/"episode.mp4"))
            self.assertFalse((dest/"engine").exists())
            self.assertEqual((dest/"hello.wav").read_bytes(),b"recording")
            (out/"episode.mp4").write_bytes(b"mismatched version")
            with self.assertRaisesRegex(ValueError,"不符"):
                self.open(out/"episode.mp4")
            with self.assertRaisesRegex(ValueError,"已变化"):
                delivery.package(project,out,spec,spec)


if __name__=="__main__":
    unittest.main()

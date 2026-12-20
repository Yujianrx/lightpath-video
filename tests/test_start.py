"""Launcher tests use private directories and never install or open the browser."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import start


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.good=dict(drawing=True,voice=False,win64=False,exports=True,python=Path(sys.executable))
        self.out=io.StringIO()
        cm=redirect_stdout(self.out)
        cm.__enter__()
        self.addCleanup(cm.__exit__,None,None,None)

    def test_fresh_examples_existing_and_protected_sources(self):
        jobs=[start.new_project(self.root,name) for name in start.SAMPLES]
        second=start.new_project(self.root,"launch")
        self.assertNotIn(second,jobs)
        for path in [*jobs,second]:
            self.assertEqual(start.existing(path/"episode.json"),path)
        with self.assertRaises(ValueError):start.existing(ROOT/"assets"/"launch")
        with self.assertRaises(ValueError):start.new_project(ROOT/"assets","launch")
        with self.assertRaises(ValueError):start.existing(self.root)

    def test_check_never_installs_or_launches(self):
        with patch("start.setup") as install,patch("start.launch") as launch,patch("start.preview") as preview:
            for ok,code in ((True,0),(False,1)):
                with patch("start.detect",return_value=dict(self.good,drawing=ok)):
                    self.assertEqual(start.main(["--check"]),code)
            install.assert_not_called()
            launch.assert_not_called()
            preview.assert_not_called()

    def test_interactive_launch_and_reopen(self):
        root=self.root/"工程 有空格"
        with patch("start.detect",return_value=self.good),patch("start.subprocess.call",return_value=0) as call,\
                patch("start.check_assets"):
            with patch("builtins.input",side_effect=["1"]):
                self.assertEqual(start.main(["--workspace",str(root)]),0)
            project=next(root.iterdir())
            self.assertEqual(call.call_args.args[0][-3:],["edit",str(project),"--open"])
            with patch("builtins.input",side_effect=["o","1"]):
                self.assertEqual(start.main(["--workspace",str(root)]),0)
            self.assertEqual(call.call_args.args[0][-3:],["edit",str(project),"--open"])
            self.assertEqual(start.main(["--project",str(project/"episode.json")]),0)
            self.assertNotIn("--art",call.call_args.args[0])

    def test_missing_assets_and_setup_failure_explained(self):
        with patch("start.BASE",self.root),self.assertRaisesRegex(ValueError,"完整解压"):
            start.launch(self.good["python"],self.root)
        with patch("builtins.input",return_value="y"),\
                patch("start.subprocess.run",side_effect=subprocess.CalledProcessError(1,"mock")),\
                self.assertRaisesRegex(ValueError,"磁盘空间"):
            start.setup(dict(self.good,drawing=False))

    def test_setup_explicit_opt_in(self):
        status=dict(self.good,drawing=False)
        with patch("start.subprocess.run") as run:
            with patch("builtins.input",return_value=""):
                self.assertFalse(start.setup(status))
            run.assert_not_called()
            with self.assertRaises(ValueError):start.setup(status,True)
            run.assert_not_called()
            with patch("builtins.input",return_value="y"):
                self.assertTrue(start.setup(status))
                self.assertEqual(run.call_args.args[0][-1],"--no-speech")
                run.reset_mock()
                self.assertTrue(start.setup(dict(status,win64=True),True))
                self.assertEqual([x.args[0][-1] for x in run.call_args_list],["--no-speech","--model-only"])

    def test_offline_preview_needs_no_runtime(self):
        (self.root/"START.html").write_text("offline",encoding="utf8")
        with patch("start.BASE",self.root),patch("start.detect") as detect,patch("start.webbrowser.open") as show:
            self.assertEqual(start.main(["--preview"]),0)
            detect.assert_not_called()
            show.assert_called_once_with((self.root/"START.html").as_uri())

    def test_wrappers(self):
        command=ROOT/"启动光迹.cmd"
        script=ROOT/"start.command"
        self.assertNotIn(b"\r",script.read_bytes())
        if os.name=="nt":
            self.assertIn(b"\r\n",command.read_bytes())
        elif shutil.which("sh"):
            subprocess.run(["sh","-n",str(script)],check=True)

if __name__=="__main__":
    unittest.main()

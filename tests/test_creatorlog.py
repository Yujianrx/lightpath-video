"""Fixtures only. These deliberately small samples do not stand for real viewers."""
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import creatorlog as log


class CreatorLogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / log.FOLDER
        self.fixture = dict(topic="示例题", source="测试", version="A", window="同一轮",
                            audience="测试组", sample=8, held=6, observed=True)

    def record(self, **changes):
        return log.append(self.root, "record", **{**self.fixture, **changes})

    def test_explicit_directory_only(self):
        self.assertEqual(log.context(self.root), {})
        self.assertFalse(self.folder.exists())
        for path in [None, "", self.root / "missing"]:
            with self.assertRaises(ValueError):
                log.context(path)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_patch_preferences_without_rewriting(self):
        self.assertEqual(log.append(self.root, "prefer", audience="店长", style="素描"), 1)
        first = self.folder / "00000001.entry"
        before = first.read_bytes()
        log.append(self.root, "prefer", style="流光", like="双杯", avoid="快闪")
        self.assertEqual(first.read_bytes(), before)
        self.assertEqual(log.context(self.root)["preferences"],
                         dict(audience="店长", style="流光", like="双杯", avoid="快闪"))
        for fields in [{}, {"style": " "}, {"style": False}, {"email": "test"},
                       {"avoid": "字" * 121}, {"like": "双杯\n快闪"}]:
            with self.assertRaises(ValueError):
                log.append(self.root, "prefer", **fields)
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    def test_counts_are_people_and_missing_is_not_zero(self):
        self.record(finished=4, tested=4, understood=3, saved=0)
        summary = log.context(self.root)["feedback"][0]
        self.assertEqual(summary["held_pct"], 75)
        self.assertEqual(summary["finished_pct"], 50)
        self.assertEqual(summary["understood_pct"], 75)
        self.assertEqual(summary["saved_pct"], 0)
        self.assertNotIn("shared_pct", summary)
        self.assertNotIn("shared", summary)

    def test_invalid_feedback_has_no_side_effects(self):
        for changes in [dict(source=" "), dict(held=8.0), dict(held=False),
                        dict(sample=0), dict(sample=-1), dict(held=9), dict(finished=7),
                        dict(shared=-1), dict(saved=9), dict(tested=4),
                        dict(understood=0), dict(tested=9, understood=0),
                        dict(tested=0, understood=0), dict(tested=2, understood=3),
                        dict(observed=False), dict(observed=1), dict(name="test")]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.record(**changes)
        with self.assertRaises(ValueError):
            log.append(self.root, "record", **{k:v for k,v in self.fixture.items() if k != "held"})
        self.assertFalse(self.folder.exists())

    def test_comparison_scope_and_topic_filter(self):
        self.record()
        self.record(version="B")
        self.record(version="C", audience="另一组")
        self.record(version="D", window="另一轮")
        self.record(version="E", source="另一来源")
        self.record(version="F", topic="另一题")
        current = log.context(self.root)
        self.assertEqual(current["same_scope"], [[1, 2]])
        self.assertNotIn("winner", current)
        self.assertEqual(log.context(self.root, topic="示例题")["feedback_count"], 5)
        self.assertEqual(log.context(self.root, topic="其他题"), {})
        with self.assertRaisesRegex(ValueError, "已有数据"):
            self.record(held=7)
        self.record(version="G")
        current = log.context(self.root)
        self.assertEqual(current["feedback_count"], 7)
        self.assertEqual(len(current["feedback"]), 6)
        self.assertEqual(current["same_scope"], [[2, 7]])

    def test_malformed_file_and_limits(self):
        self.record()
        first = self.folder / "00000001.entry"
        with patch.object(log, "MAX_ENTRIES", 1):
            with self.assertRaises(ValueError):
                self.record(version="B")
        for data in [b"x" * (log.MAX_BYTES + 1), b"[]", b"null", b"{", b"\xff",
                     b'{"schema":"creator-1","kind":"record","data":{}}']:
            first.write_bytes(data)
            with self.assertRaises(ValueError):
                self.record(version="B")
            self.assertEqual(first.read_bytes(), data)

    def test_no_overwrite_or_concurrent_replace(self):
        self.folder.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            self.record()
        self.assertEqual(self.folder.read_bytes(), b"keep")
        self.folder.unlink()
        self.record()
        first = self.folder / "00000001.entry"
        original = first.read_bytes()
        # A competing process already committed its first entry after our scan.
        with patch.object(log, "_load", return_value=[]), self.assertRaises(FileExistsError):
            self.record(version="B")
        self.assertEqual(first.read_bytes(), original)

    def test_rejects_link_metadata(self):
        # Windows symlink creation can require elevation. Exercise both lstat shapes.
        actual = Path.lstat
        for link in [SimpleNamespace(st_mode=stat.S_IFLNK),
                     SimpleNamespace(st_mode=stat.S_IFDIR,
                                     st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)]:
            def status(p):
                return link if p == self.folder else actual(p)
            with patch.object(Path, "lstat", status), self.assertRaises(ValueError):
                self.record()
        self.assertFalse(self.folder.exists())

    def test_cli_round_trip(self):
        args = [str(self.root), "record", "--topic", "示例题", "--version", "A", "--audience",
                "测试组", "--window", "同一轮", "--source", "测试", "--sample", "8", "--held", "6"]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            log.main(args)
        with redirect_stdout(io.StringIO()):
            log.main(args + ["--observed"])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            log.main([str(self.root), "show", "--topic", "示例题"])
        self.assertEqual(json.loads(buffer.getvalue()), log.context(self.root))


if __name__ == "__main__":
    unittest.main()

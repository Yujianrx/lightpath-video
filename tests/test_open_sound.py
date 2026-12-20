"""Opening audio, dialogue protection and portable project checks without TTS."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import casebook, delivery, identity, projects, studio, voice

HZ, STEP = voice.HZ, voice.STRIDE


class OpeningAudio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.out = self.project / "render"
        self.out.mkdir()
        self.raw = {"title": "两杯拿铁", "follow": False, "scenes": [
            {"chapter": "拿铁", "view": "focus", "headline": "九块？",
             "lines": [{"text": "这杯多少钱？", "audio": "speech.wav"}]}]}
        self.track = {"frames": 120, "panels": [{"lines": [
            {"start": 15, "end": 40, "source": "recording"}]}]}
        self.dry = np.zeros(120*STEP)
        self.dry[15*STEP:40*STEP] = .24*np.sin(.081*np.arange(25*STEP))
        voice.save_wave(self.project/"speech.wav", self.dry[15*STEP:40*STEP])

    def generate(self, options):
        spec = identity.resolve(dict(self.raw, identity=options), self.project)
        path = self.out/"voice.wav"
        voice.save_wave(path, self.dry)
        before = path.read_bytes()
        identity.mix(self.out, self.track, spec)
        self.assertEqual((self.out/"dry.wav").read_bytes(), before)
        mix = voice.read_pcm(path)
        self.assertEqual(len(mix), len(self.dry))
        self.assertLessEqual(np.max(np.abs(mix)), .971)
        report = json.loads((self.out/"mix.json").read_text("utf8"))
        return mix, report

    def test_validation_and_disabled_cue(self):
        for sound in (True, {}, [], 1, "", None, {"tone": 4}, {"tone": []},
                      {"tone": "bad"}, {"file": "../cup.wav"}, {"file": "cup.py"},
                      {"tone": "tap", "file": "speech.wav"}, {"tone": "tap", "start": 2},
                      *({"tone": "tap", "gain": g} for g in [False, -1, .31, float("nan")])):
            with self.subTest(sound=sound), self.assertRaises((ValueError, FileNotFoundError)):
                identity.resolve({"identity": {"open_sound": sound}}, self.project)
        for start in (-.1, 61, False, True, "1", None, float("nan"), float("inf"), {}):
            with self.subTest(start=start), self.assertRaises(ValueError):
                identity.resolve({"identity": {"music": {"style": "warm", "start": start}}}, self.project)
        for sound in (False, {"tone": "ping", "gain": 0}):
            spec = identity.resolve(dict(self.raw, identity={"open_sound": sound}), self.project)
            identity.mix(self.out, self.track, spec)
            self.assertFalse((self.out/"mix.json").exists())

    def test_delayed_score_keeps_dry_lead_and_uses_active_cue_end(self):
        bed = {"style": "warm", "start": "after_first_line"}
        for end in (40, 53):
            self.track["panels"][0]["lines"][0]["end"] = end
            mix, report = self.generate({"music": bed})
            self.assertEqual(report["music_start_frame"], end)
            self.assertLess(np.max(np.abs(mix[:end*STEP]-self.dry[:end*STEP])), .00005)
            self.assertGreater(np.max(np.abs(mix[end*STEP:])), .01)
        mix, report = self.generate({"music": {"style": "bright", "start": 2.125}})
        self.assertEqual(report["music_start_frame"], 64)
        self.assertLess(np.max(np.abs(mix[:64*STEP]-self.dry[:64*STEP])), .00005)
        mix, report = self.generate({"music": {"style": "bright", "start": 4}})
        self.assertIsNone(report["music_start_frame"])
        self.assertLess(np.max(np.abs(mix-self.dry)), .00005)

    def test_legacy_and_explicit_zero_sound_identical(self):
        basic, report = self.generate({"music": "bright"})
        self.assertEqual(report, {"music": "bright", "events": []})
        new, _ = self.generate({"music": {"style": "bright", "start": 0}, "open_sound": False})
        np.testing.assert_array_equal(new, basic)

    def test_tone_starts_before_music_and_does_not_move_lips(self):
        spec = identity.resolve(dict(self.raw, identity={"open_sound": "tap", "actor": "spark",
            "music": {"style": "warm", "start": "after_first_line"}}), self.project)
        path = self.out/"voice.wav"
        voice.save_wave(path, self.dry)
        identity.mix(self.out, self.track, spec, audition=True)
        self.assertFalse((self.out/"mix.json").exists())
        identity.mix(self.out, self.track, spec)
        self.assertGreater(np.max(np.abs(voice.read_pcm(path)[:STEP])), .04)
        self.assertEqual(spec["_identity"]["_mouth"][0], 0)
        info = json.loads((self.out/"mix.json").read_text("utf8"))
        self.assertEqual(info["open_sound"]["tone"], "tap")
        self.assertEqual(info["open_sound"]["frame"], 0)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg")
    def test_one_shot_room_audio_ducks_under_speech_and_never_loops(self):
        path = self.project / "杯子.wav"
        voice.save_wave(path, .9*np.sin(.117*np.arange(2*HZ+373)))
        before = path.read_bytes()
        mix, info = self.generate({"open_sound": {"file": path.name, "gain": .2}})
        self.assertEqual(path.read_bytes(), before)
        effect = np.abs(mix-self.dry)
        self.assertGreater(np.max(effect[:STEP]), .15)
        self.assertLessEqual(np.max(effect), .2001)
        self.assertLess(np.max(effect[15*STEP:40*STEP]), .025)
        self.assertEqual(np.max(effect[2*HZ+373:]), 0)
        self.assertEqual(info["open_sound"]["file"], path.name)
        voice.save_wave(path, np.zeros(2*HZ))
        with self.assertRaisesRegex(ValueError, "静音"):
            self.generate({"open_sound": path.name})

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg")
    def test_transients_and_quiet_input_are_not_amplified_by_opening(self):
        fx = np.zeros(5*HZ)
        fx[900] = .009
        fx[2*HZ:4*HZ] = .003
        voice.save_wave(self.project/"quiet.wav", fx)
        mix, info = self.generate({"open_sound": "quiet.wav"})
        self.assertLessEqual(np.max(np.abs(mix-self.dry)), .0091)
        self.assertEqual(info["open_sound"]["samples"], 3*HZ)
        self.assertEqual(mix[3*HZ-1], 0)
        impulse = np.zeros(HZ)
        impulse[HZ//2] = .94
        voice.save_wave(self.project/"transient.wav", impulse)
        mix, _ = self.generate({"music": {"file": "transient.wav", "start": "after_first_line"}})
        self.assertGreater(np.max(np.abs(mix[:40*STEP])), .239)
        self.assertLessEqual(np.max(np.abs(mix[40*STEP:])), .241)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg")
    def test_first_chime_replaced_only_when_implicit(self):
        story = dict(self.raw, identity={"open_sound": "tap"})
        story["scenes"].append(dict(story["scenes"][0], chapter="碰杯"))
        spec = identity.resolve(story, self.project)
        track = voice.build(spec, self.project, self.out)
        pcm = voice.read_pcm(self.out/"voice.wav")
        self.assertEqual(np.max(np.abs(pcm[:STEP])), 0)
        pos = track["chapters"][1]["start"]*STEP
        self.assertGreater(np.max(np.abs(pcm[pos:pos+STEP])), .01)
        voice.build(dict(spec, chime=True), self.project, self.out)
        self.assertGreater(np.max(np.abs(voice.read_pcm(self.out/"voice.wav")[:STEP])), .01)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg + ffprobe")
    def test_portable_project_round_trip_and_updated_audio_guard(self):
        path = self.project / "碰杯.wav"
        voice.save_wave(path, .22*np.sin(.088*np.arange(HZ//4)))
        raw = dict(self.raw, identity={"open_sound": path.name,
            "music": {"style": "warm", "start": "after_first_line"}})
        casebook.save(self.project/"episode.json", raw)
        subprocess.run([sys.executable, "-B", "-X", "utf8", str(ROOT/"scripts/studio.py"),
            "deliver", str(self.project), "--height", "540"], check=True)
        spec, _, _ = studio.compile_spec(raw, self.project)
        self.assertIn(Path(path.name), identity.files(spec, self.project))
        with zipfile.ZipFile(self.out/"project.lightpath") as z:
            self.assertEqual(z.read(path.name), path.read_bytes())
            self.assertIn("reference/mix.json", z.namelist())
        reopened = projects.open_source(self.out/"project.lightpath", self.project/"副本")
        self.assertEqual((reopened/path.name).read_bytes(), path.read_bytes())
        voice.save_wave(path, .15*np.sin(.041*np.arange(HZ//4)))
        with self.assertRaisesRegex(ValueError, "变化"):
            delivery.package(self.project, self.out, spec, raw)

"""Mesh geometry, rig motion, both render paths and project portability."""
import json
from pathlib import Path
import tempfile
import struct
import sys
import unittest
from unittest.mock import patch
import numpy as np
import skia
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import casebook, characters, identity, ink


class Characters(unittest.TestCase):
    def test_glb_scene_and_materials(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"host.glb"
            characters.export_glb({"pose":"wave"},path,.5)
            buf = path.read_bytes()
            self.assertEqual(struct.unpack_from("<4sII",buf),(b"glTF",2,len(buf)))
            n, name = struct.unpack_from("<I4s",buf,12)
            self.assertEqual(name,b"JSON")
            doc = json.loads(buf[20:20+n])
            size, chunk = struct.unpack_from("<I4s",buf,20+n)
            self.assertEqual((size,chunk),(len(buf)-28-n,b"BIN\0"))
            nodes = doc["nodes"]
            self.assertEqual(nodes[doc["scenes"][0]["nodes"][0]]["name"],"root")
            self.assertTrue(characters.BONES.issubset({node["name"] for node in nodes}))
            self.assertEqual(len(nodes),1+sum(len(node.get("children",[])) for node in nodes))
            for view in doc["bufferViews"]:
                self.assertEqual(view["byteOffset"]%4,0)
                self.assertLessEqual(view["byteOffset"]+view["byteLength"],size)
            for mesh in doc["meshes"]:
                p = mesh["primitives"][0]
                idx = doc["accessors"][p["indices"]]
                accessor = doc["accessors"][p["attributes"]["POSITION"]]
                offset = 28+n+doc["bufferViews"][idx["bufferView"]]["byteOffset"]
                indices = np.frombuffer(buf,"<u2",count=idx["count"],offset=offset)
                self.assertLess(int(indices.max()),accessor["count"])
                self.assertIn("COLOR_0",p["attributes"])

    def test_editor(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"cast.json"
            characters.save({"shirt":"#123ABC","pose":"wave"},path)
            c = characters.load("cast.json",tmp)
            self.assertEqual(c["shirt"],"#123ABC")
            spec = identity.resolve({"character":"cast.json"},tmp)
            self.assertIn(Path("cast.json"),identity.files(spec,tmp))
            with self.assertRaises(FileExistsError):
                characters.save({},path)
            for bad in ({"bones":{"???":[0,0,0]}},{"parts":[{"bone":"head"}]},
                        {"keyframes":[{"time":5},{"time":2}]},{"shirt":"red"},{"light":float("nan")}):
                with self.assertRaises(ValueError):
                    characters.load(bad)

    def test_cues_and_interpolation(self):
        c = characters.load({"yaw":10,"keyframes":[{"time":4,"yaw":-20,"bones":{"head":[0,10,20]}}]})
        state = characters._state(c,2)
        self.assertEqual(state["yaw"],-5)
        self.assertEqual(state["bones"]["head"],[0,5,10])
        def rig(age, mouth=0):
            return characters._bones(state,2,mouth,"point",age,None)
        self.assertGreater(np.linalg.norm(rig(-1)["wristL"][1]-rig(.5)["wristL"][1]),.65)
        self.assertFalse(np.allclose(rig(.5)["mouth"][0],rig(.5,1)["mouth"][0]))
        for k in characters.BONES:
            self.assertTrue(np.allclose(rig(-1)[k][1],rig(2)[k][1]))

    def test_raster(self):
        def render(model,yaw):
            surf = skia.Surface(200,200)
            d = ink.Brush(surf.getCanvas())
            characters.render(d,characters.load({"model":model,"yaw":yaw}),100,100,183,.78,.38,"wave",.4)
            return surf.makeImageSnapshot().toarray()
        front = render("host",0)
        self.assertGreater(np.max(front[:,:,:3]),170)
        self.assertGreater(np.count_nonzero(front[:,:,3]),3500)
        self.assertFalse(np.array_equal(front,render("host",60)))
        with patch.object(characters,"_depth",return_value=None):
            self.assertGreater(np.count_nonzero(render("robot",-30)[:,:,3]),3500)

    def test_sample(self):
        spec = casebook.resolve(json.loads((ROOT/"assets/host/episode.json").read_text(encoding="utf8")))
        host = identity.resolve(spec,ROOT/"assets/host")
        self.assertEqual(host["scenes"][-1]["detail"],"25%")
        self.assertEqual(host["_character"]["model"],"host")


if __name__ == "__main__":
    unittest.main()

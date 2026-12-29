"""Offline API tests; only the detector boundary is mocked, never shipped as runtime behavior."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image
from fastapi.testclient import TestClient
from backend.main import app
from backend import scanner

class Tensor:
    def __init__(self,x): self.x=x
    def detach(self): return self
    def cpu(self): return self
    def tolist(self): return self.x

class FixtureDetector:
    names={0:"30C",1:"DN_bleach"}
    def predict(self,source,**kwargs):
        w,h=source.size
        return [SimpleNamespace(names=self.names,boxes=SimpleNamespace(
            xyxy=Tensor([[w*.1,h*.2,w*.3,h*.4],[w*.45,h*.2,w*.6,h*.4]]),
            conf=Tensor([.91,.43]),cls=Tensor([0,1])))]

def photo_bytes():
    b=io.BytesIO();Image.new("RGB",(320,200),"white").save(b,format="PNG");return b.getvalue()

class TestMDA(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"MDA_WARDROBE_DB":str(Path(self.tmp.name)/"test.sqlite3"),"MDA_MODEL_PATH":str(Path(self.tmp.name)/"missing.pt")})
        self.env.start();self.client=TestClient(app)
    def tearDown(self):
        self.client.close();self.env.stop();self.tmp.cleanup()
    def add(self,name,labels,color="light"):
        r=self.client.post("/api/wardrobe",json={"name":name,"symbols":labels,"confirmed":True,"color":color})
        self.assertEqual(r.status_code,201,r.text);return r.json()["id"]
    def test_web_catalog(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertIn("MDA FabricCare",self.client.get("/").text)
        data=self.client.get("/api/symbols").json()
        self.assertEqual(len(data),49)
        self.assertTrue(all(d["known"] for d in data))
    def test_missing_model(self):
        self.assertEqual(self.client.get("/api/health").json()["status"],"missing_model")
        self.assertEqual(self.client.post("/api/scan",files={"file":("x.png",photo_bytes(),"image/png")}).status_code,503)
    def test_invalid_image(self):
        self.assertEqual(self.client.post("/api/scan",files={"file":("x.png",b"no","image/png")}).status_code,400)
    def test_real_result_serialization_with_mock_boundary(self):
        path=Path(os.environ["MDA_MODEL_PATH"]);path.touch()
        with patch.object(scanner,"load_model",return_value=(FixtureDetector(),"0")):
            r=self.client.post("/api/scan",files={"file":("x.png",photo_bytes(),"image/png")})
        self.assertEqual(r.status_code,200,r.text);d=r.json()
        self.assertEqual(d["device"],"CUDA");self.assertEqual(d["detections"][0]["class_name"],"30C")
        self.assertEqual(d["detections"][0]["box"],[.1,.2,.3,.4]);self.assertTrue(d["image"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(d["detections"][1]["title"],"Do not bleach")
    def test_wardrobe_review_gate(self):
        r=self.client.post("/api/wardrobe",json={"name":"x","symbols":["30C"],"confirmed":False})
        self.assertEqual(r.status_code,422)
        id=self.add("Shirt",["30C","machine_wash_normal"])
        self.assertEqual(len(self.client.get("/api/wardrobe").json()),1)
        self.assertEqual(self.client.delete("/api/wardrobe/"+id).status_code,200)
        self.assertEqual(self.client.get("/api/wardrobe").json(),[])
    def test_compatibility_confirmed(self):
        a=self.add("A",["30C","machine_wash_delicate","DN_bleach"])
        b=self.add("B",["40C","machine_wash_normal"])
        d=self.client.post("/api/compatibility",json={"ids":[a,b]}).json()
        self.assertEqual(d["status"],"conditional")
        self.assertTrue(any("30°C" in n for n in d["notes"]))
    def test_compatibility_blocker_and_unknown(self):
        a=self.add("A",["DN_wash"])
        b=self.add("B",["40C","machine_wash_normal"])
        d=self.client.post("/api/compatibility",json={"ids":[a,b]}).json()
        self.assertEqual(d["status"],"separate")
        c=self.add("C",["unknown class"])
        d=self.client.post("/api/compatibility",json={"ids":[b,c]}).json()
        self.assertEqual(d["status"],"review")

if __name__=="__main__": unittest.main()

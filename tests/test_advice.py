def ocr_fixture():
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (600, 240), "white")
    ImageDraw.Draw(im).text((300,110), "100% COTTON", fill="black", anchor="mm", font=ImageFont.load_default(size=28))
    buffer = BytesIO()
    im.save(buffer, "WEBP", lossless=True)
    return buffer.getvalue()

import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend import ocr
from backend.advice import stain_guide
class TestExtended(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"MDA_WARDROBE_DB":str(Path(self.tmp.name)/"wardrobe.sqlite3")})
        self.env.start();self.client=TestClient(app)
    def tearDown(self):self.client.close();self.env.stop();self.tmp.cleanup()
    def create(self,name,symbols,**opts):
        d={"name":name,"symbols":symbols,"confirmed":True,"color":"light","material":"100% Cotton","garment_type":"top","label_text":"30C"};d.update(opts)
        r=self.client.post("/api/wardrobe",json=d);self.assertEqual(r.status_code,201,r.text);return r.json()
    def test_confirmed_care_preview(self):
        x={"name":"Sweater","symbols":["hand_wash","DN_bleach"],"confirmed":True,"material":"100% wool"}
        d=self.client.post("/api/care-advice",json=x).json()
        self.assertIn("spa day",d["headline"]);self.assertTrue(d["warnings"])
        x["confirmed"]=False
        self.assertEqual(self.client.post("/api/care-advice",json=x).status_code,422)
    def test_edit_metadata(self):
        a=self.create("Shirt",["30C","DN_bleach"])
        p={k:a[k] for k in ["name","symbols","confirmed","color","material","garment_type","label_text"]}
        p["material"]="100% wool";p["name"]="Sweater"
        r=self.client.put("/api/wardrobe/"+a["id"],json=p);self.assertEqual(r.status_code,200);self.assertEqual(r.json()["id"],a["id"]);self.assertEqual(r.json()["material"],"100% wool")
    def test_reject_invalid_photo(self):
        r=self.client.post("/api/wardrobe",json={"name":"x","symbols":["30C"],"confirmed":True,"photo":"data:text/html;base64,AAAA"});self.assertEqual(r.status_code,400)
    def test_pairings(self):
        a=self.create("Shirt",["30C","machine_wash_normal"]);b=self.create("Jeans",["40C","machine_wash_normal"])
        c=self.create("Wool",["hand_wash","30C"])
        d=self.client.get("/api/pairings").json()
        self.assertEqual(len(d["groups"]),1);self.assertEqual(d["groups"][0]["temperature_ceiling"],30)
        self.assertEqual(set(d["groups"][0]["ids"]),{a["id"],b["id"]});self.assertIn(c["id"],[x["id"] for x in d["separate"]])
    def test_machine_heat_and_bleach_warnings(self):
        a=self.create("Wool",["30C","hand_wash","DN_bleach","DN_tumble_dry"])
        data={"ids":[a["id"]],"program":"wool","temperature":40,"cycle":"normal","bleach":True,"drying":"tumble_high"}
        d=self.client.post("/api/machine-check",json=data).json();self.assertEqual(d["status"],"separate");self.assertEqual(len(d["risks"]),4)
    def test_machine_unknown_not_pass(self):
        a=self.create("Shirt",["30C","machine_wash_normal"])
        d=self.client.post("/api/machine-check",json={"ids":[a["id"]],"program":"eco"}).json();self.assertEqual(d["status"],"review")
    def test_confirmed_text_restrictions(self):
        a=self.create("Shirt",["30C","machine_wash_normal"],label_text="DO NOT BLEACH")
        d=self.client.post("/api/machine-check",json={"ids":[a["id"]],"temperature":30,"cycle":"normal","bleach":True}).json()
        self.assertEqual(d["status"],"separate")
        self.assertTrue(any("bleach" in x.lower() for x in d["risks"]))
    def test_stain_blocked(self):
        a=self.create("Dry clean",["DN_wash"],material="Silk")
        d=self.client.post("/api/stain-guide",json={"id":a["id"],"stain":"coffee"}).json();self.assertEqual(d["status"],"review");self.assertNotIn("Machine wash"," ".join(d["steps"]))
    def test_ocr_candidates(self):
        d=ocr.extract("100% COTTON\nDO NOT BLEACH\n羊毛 50％")
        self.assertIn("100% Cotton",d["material_candidates"]);self.assertIn("50% Wool",d["material_candidates"]);self.assertIn("Do not bleach mentioned",d["instruction_candidates"]);self.assertIn("Do not bleach mentioned",ocr.extract("DONOTBLEACH")["instruction_candidates"])
    def test_ocr_optional_runtime(self):
        with patch.object(ocr,"executable",return_value=None):
            self.assertFalse(self.client.get("/api/ocr/status").json()["available"])
            r=self.client.post("/api/ocr",files={"file":("label.webp",ocr_fixture(),"image/webp")})
            self.assertEqual(r.status_code,503)
    def test_actual_ocr_when_available(self):
        if "eng" not in ocr.status()["languages"]: self.skipTest("Tesseract English data not installed")
        r=self.client.post("/api/ocr",files={"file":("label.webp",ocr_fixture(),"image/webp")},data={"language":"eng","center_crop":"true"})
        self.assertEqual(r.status_code,200,r.text);self.assertTrue(r.json()["text"]);self.assertFalse(r.json()["verified"])
if __name__=="__main__": unittest.main()

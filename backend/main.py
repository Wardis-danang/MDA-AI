"""MDA FabricCare local API and web frontend."""
import base64, logging, binascii, io
from PIL import Image, UnidentifiedImageError
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from . import scanner, wardrobe, ocr, advice
from .care import catalog, wash_check
app=FastAPI(title="MDA FabricCare",version="3.0.0")
log=logging.getLogger(__name__)

@app.get("/api/health")
def health(): return scanner.status()

@app.get("/api/symbols")
def symbols(): return catalog()

@app.post("/api/scan")
async def scan(file:UploadFile=File(...), confidence:float=Form(.25,ge=.05,le=.95), enhance_dark:bool=Form(False)):
    try:
        data=await file.read(scanner.MAX_BYTES+1)
        if len(data)>scanner.MAX_BYTES: raise HTTPException(413,"Choose an image up to 15 MB.")
        return await run_in_threadpool(scanner.scan,data,confidence,enhance_dark)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except FileNotFoundError as exc: raise HTTPException(503,str(exc)) from exc
    except Exception as exc:
        if isinstance(exc,HTTPException): raise
        log.exception("Scan failed")
        raise HTTPException(503,"Scan failed. Check best.pt, installed requirements and the terminal log.") from exc
    finally: await file.close()

@app.post("/api/enhance")
async def enhance(file:UploadFile=File(...),method:str=Form("zero-dce")):
    try:
        data=await file.read(scanner.MAX_BYTES+1)
        if len(data)>scanner.MAX_BYTES: raise HTTPException(413,"Choose an image up to 15 MB.")
        from .enhance import enhance as run
        result=await run_in_threadpool(run,data,method)
        for key in ("original","enhanced"):
            result[key]="data:image/png;base64,"+base64.b64encode(result[key]).decode()
        return result
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except Exception as exc:
        if isinstance(exc,HTTPException): raise
        log.exception("Enhancement failed")
        raise HTTPException(503,"Image enhancement failed. Check the terminal log.") from exc
    finally: await file.close()

class Garment(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    color:Literal["light","dark","unknown"]="unknown"
    symbols:list[str]=Field(min_length=1,max_length=100)
    confirmed:Literal[True]
    notes:str=Field(default="",max_length=500)
    material:str=Field(default="",max_length=160)
    garment_type:Literal["top","bottom","outerwear","dress","sportswear","accessory","other"]="other"
    label_text:str=Field(default="",max_length=6000)
    photo:str=Field(default="",max_length=400000)
class Load(BaseModel):
    ids:list[str]=Field(min_length=2,max_length=100)

@app.get("/api/wardrobe")
def list_wardrobe(): return wardrobe.all_items()

def checked_garment(item:Garment):
    data=item.model_dump(); data["name"]=data["name"].strip()
    data["symbols"]=list(dict.fromkeys(s.strip() for s in data["symbols"] if s.strip()))
    if not data["name"] or not data["symbols"] or any(len(s)>200 for s in data["symbols"]):
        raise HTTPException(400,"Enter a garment name and valid symbols.")
    if data["photo"]:
        try:
            prefix,payload=data["photo"].split(",",1)
            if prefix!="data:image/jpeg;base64": raise ValueError("JPEG required")
            raw=base64.b64decode(payload,validate=True)
            with Image.open(io.BytesIO(raw)) as im:
                if im.format!="JPEG" or im.width*im.height>600000: raise ValueError("Invalid thumbnail")
                im.verify()
        except (ValueError,binascii.Error,UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc:
            raise HTTPException(400,"Invalid garment thumbnail.") from exc
    return data

@app.post("/api/wardrobe",status_code=201)
def create(item:Garment): return wardrobe.save(checked_garment(item))

@app.put("/api/wardrobe/{item_id}")
def edit(item_id:str,item:Garment):
    saved=wardrobe.update(item_id,checked_garment(item))
    if not saved: raise HTTPException(404,"Garment not found.")
    return saved

@app.delete("/api/wardrobe/{item_id}")
def remove(item_id:str):
    if not wardrobe.delete(item_id): raise HTTPException(404,"Garment not found.")
    return {"deleted":True}

@app.post("/api/compatibility")
def compatibility(load:Load):
    all_g={item["id"]:item for item in wardrobe.all_items()}
    ids=list(dict.fromkeys(load.ids))
    if len(ids)<2 or any(x not in all_g for x in ids): raise HTTPException(400,"Select at least two existing garments.")
    return wash_check([all_g[x] for x in ids])


@app.get("/api/ocr/status")
def ocr_status(): return ocr.status()

@app.post("/api/ocr")
async def read_text(file:UploadFile=File(...),language:Literal["eng","chi_tra","eng+chi_tra"]=Form("eng"),center_crop:bool=Form(False)):
    try:
        data=await file.read(scanner.MAX_BYTES+1)
        if len(data)>scanner.MAX_BYTES: raise HTTPException(413,"Choose an image up to 15 MB.")
        return await run_in_threadpool(ocr.read,data,language,center_crop)
    except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    except RuntimeError as exc: raise HTTPException(503,str(exc)) from exc
    finally: await file.close()

def find_items(ids):
    all_g={x["id"]:x for x in wardrobe.all_items()}
    unique=list(dict.fromkeys(ids))
    if not unique or any(x not in all_g for x in unique): raise HTTPException(400,"Choose existing garments.")
    return [all_g[x] for x in unique]

@app.post("/api/care-advice")
def preview_advice(item:Garment): return advice.garment_advice(checked_garment(item))

@app.get("/api/wardrobe/{item_id}/advice")
def item_advice(item_id:str): return advice.garment_advice(find_items([item_id])[0])

@app.get("/api/pairings")
def pairings(): return advice.pairings(wardrobe.all_items())

class Machine(BaseModel):
    ids:list[str]=Field(min_length=1,max_length=100)
    program:Literal["cotton","synthetics","delicate","wool","eco","quick","other"]="other"
    temperature:int|None=Field(default=None,ge=0,le=100)
    cycle:Literal["unknown","normal","delicate","permanent_press"]="unknown"
    bleach:bool=False
    drying:Literal["none","tumble_no_heat","tumble_low","tumble_medium","tumble_high"]="none"

@app.post("/api/machine-check")
def machine_check(data:Machine):
    return advice.machine_check(find_items(data.ids),data.program,data.temperature,data.cycle,data.bleach,data.drying)

class Stain(BaseModel):
    id:str
    stain:Literal["coffee","food","oil","mud","ink","unknown"]="unknown"

@app.post("/api/stain-guide")
def stain_guide(data:Stain): return advice.stain_guide(find_items([data.id])[0],data.stain)

app.mount("/",StaticFiles(directory=Path(__file__).resolve().parents[1]/"frontend",html=True),name="frontend")

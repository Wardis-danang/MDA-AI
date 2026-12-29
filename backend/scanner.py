"""MDA RT-DETR inference; use the trained local checkpoint only."""
from functools import lru_cache
from pathlib import Path
from threading import RLock
import base64, io, os, time, importlib.util, logging
from PIL import Image, ImageOps, UnidentifiedImageError
from .care import describe

ROOT=Path(__file__).resolve().parents[1]
MAX_BYTES=15*1024*1024
LOCK=RLock()
def checkpoint():
    override=os.environ.get("MDA_MODEL_PATH")
    if override:
        return Path(override).expanduser().resolve()
    options=[ROOT/"models"/"best.pt"]
    for base in (ROOT, ROOT.parent):
        for relative in ("runs/detect/runs/detect/models/fabriccare_rtdetr_fast/weights/best.pt",
                         "runs/detect/models/fabriccare_rtdetr_fast/weights/best.pt"):
            options.append(base/relative)
    return next((p for p in options if p.is_file()),options[0])

def status():
    path=checkpoint()
    if not path.is_file():
        return {"status":"missing_model","model":"RT-DETR Fast","message":"Copy your trained best.pt to models/best.pt, then retry."}
    if not importlib.util.find_spec("ultralytics") or not importlib.util.find_spec("torch"):
        return {"status":"missing_runtime","model":"RT-DETR Fast","message":"Install the Python requirements in your training environment."}
    try:
        with LOCK:
            model, device=load_model(str(path))
            names=model.names
            count=len(names)
        return {"status":"ready","model":"RT-DETR Fast","device":"CUDA" if device!="cpu" else "CPU","classes":count}
    except Exception as exc:
        logging.getLogger(__name__).exception("Checkpoint load failed")
        return {"status":"error","model":"RT-DETR Fast","message":f"Could not load best.pt: {type(exc).__name__}. Check the server log and checkpoint."}

@lru_cache(maxsize=1)
def load_model(path):
    import torch
    from ultralytics import RTDETR
    device=os.environ.get("MDA_DEVICE", "0" if torch.cuda.is_available() else "cpu")
    # Only load the user's known, local trusted training checkpoint.
    model=RTDETR(path)
    model.to("cpu" if device=="cpu" else (f"cuda:{device}" if device.isdigit() else device))
    return model, device

def decode(data):
    if not data or len(data)>MAX_BYTES: raise ValueError("Choose an image up to 15 MB.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("JPEG","PNG","WEBP"): raise ValueError("Use a JPG, PNG or WEBP image.")
            if im.width*im.height>30_000_000: raise ValueError("Image must be under 30 megapixels.")
            return ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc:
        raise ValueError("This is not a readable image.") from exc

def image_uri(image):
    b=io.BytesIO(); image.save(b,format="JPEG",quality=92)
    return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()

def scan(data, confidence=0.25, enhance_dark=False):
    image=decode(data)
    path=checkpoint()
    if not path.is_file(): raise FileNotFoundError("Your trained best.pt is missing. Copy it into models/best.pt.")
    if enhance_dark:
        from .enhance import enhance
        image=Image.open(io.BytesIO(enhance(data,"zero-dce")["enhanced"])).convert("RGB")
    start=time.perf_counter()
    with LOCK:
        model, device=load_model(str(path))
        result=model.predict(source=image, imgsz=640, conf=confidence, device=device, verbose=False)[0]
        names=result.names
        boxes=result.boxes
        coords=boxes.xyxy.detach().cpu().tolist()
        scores=boxes.conf.detach().cpu().tolist()
        classes=boxes.cls.detach().cpu().tolist()
    w,h=image.size
    detections=[]
    for (x1,y1,x2,y2), score, cls in zip(coords,scores,classes):
        cls=int(cls); name=str(names[cls])
        norm=[round(max(0,min(1,x1/w)),6),round(max(0,min(1,y1/h)),6),round(max(0,min(1,x2/w)),6),round(max(0,min(1,y2/h)),6)]
        detections.append({"class_id":cls,"class_name":name,"confidence":round(float(score),4),"box":norm,**describe(name)})
    detections.sort(key=lambda d:(round(d["box"][1],1),d["box"][0]))
    for i,d in enumerate(detections): d["id"]=i+1
    model_names=list(names.values()) if isinstance(names,dict) else list(names)
    return {"image":image_uri(image),"width":w,"height":h,"detections":detections,"class_names":model_names,
            "device":"CPU" if device=="cpu" else "CUDA","processing_ms":round((time.perf_counter()-start)*1000),
            "enhanced":enhance_dark,"threshold":confidence}

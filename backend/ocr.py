"""Optional local OCR. Extracts candidates, never confirms care information."""
import io, os, re, shutil, subprocess
from pathlib import Path
from PIL import Image, ImageOps
from .scanner import decode

def executable():
    p=os.environ.get("MDA_TESSERACT")
    if p: return p if Path(p).is_file() else None
    installed=shutil.which("tesseract")
    if installed: return installed
    win=Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    return str(win) if win.is_file() else None

def status():
    exe=executable()
    if not exe: return {"available":False,"languages":[],"message":"Optional OCR requires Tesseract. Install it or enter label text manually."}
    try:
        r=subprocess.run([exe,"--list-langs"],capture_output=True,text=True,timeout=12,check=True)
        langs=[x.strip() for x in r.stdout.splitlines()[1:] if x.strip()]
        return {"available":"eng" in langs or "chi_tra" in langs,"languages":langs,"message":"Local OCR; verify all extracted text and material percentages."}
    except (OSError,subprocess.SubprocessError):
        return {"available":False,"languages":[],"message":"Tesseract could not be started."}

# Only explicit material percentages are suggested; no material is guessed from appearance.
MATERIAL={"cotton":"Cotton","wool":"Wool","merino":"Merino wool","polyester":"Polyester","silk":"Silk","linen":"Linen","viscose":"Viscose","rayon":"Rayon","elastane":"Elastane","spandex":"Spandex","nylon":"Nylon","acrylic":"Acrylic","棉":"Cotton","羊毛":"Wool","聚酯纖維":"Polyester","絲":"Silk","亞麻":"Linen","彈性纖維":"Elastane","尼龍":"Nylon"}
def extract(text):
    candidates=[]; normalized=text.replace("％","%")
    for material,english in MATERIAL.items():
        # avoid matching cotton as part of a longer English word
        term=re.escape(material)
        if material.isascii(): term=r"\b"+term+r"\b"
        patterns=[r"(?<!\d)(\d{1,3}(?:\.\d+)?)\s*%\s*"+term,term+r"\s*(\d{1,3}(?:\.\d+)?)\s*%"]
        for pattern in patterns:
            for m in re.finditer(pattern,normalized,flags=re.IGNORECASE):
                value=float(m.group(1))
                if 0<value<=100:
                    entry=f"{value:g}% {english}"
                    if entry not in candidates: candidates.append(entry)
    # Literal cues only, not a general translation engine.
    cues=[]
    for patterns,english in [
        (["hand wash","手洗"],"Hand wash mentioned"),
        (["do not wash","不可水洗","禁止水洗"],"Do not wash mentioned"),
        (["do not bleach","不可漂白","禁止漂白"],"Do not bleach mentioned"),
        (["do not tumble dry","不可烘乾","禁止烘乾"],"Do not tumble dry mentioned"),
        (["dry flat","平放晾乾","平放乾燥"],"Dry flat mentioned"),
        (["do not iron","不可熨燙","禁止熨燙"],"Do not iron mentioned"),
    ]:
        if any(re.sub(r"\s+","",p.casefold()) in re.sub(r"\s+","",text.casefold()) for p in patterns): cues.append(english)
    return {"material_candidates":candidates,"instruction_candidates":cues}

def read(data,language,center_crop=False):
    im=decode(data)
    config=status()
    wanted=language.split("+")
    if not config["available"] or not all(x in config["languages"] for x in wanted):
        raise RuntimeError("Selected OCR language is not installed. Install Tesseract and the language data, or enter text manually.")
    if center_crop and min(im.size)>=5:
        w,h=im.size; im=im.crop((int(w*.24),int(h*.18),max(1,int(w*.76)),max(1,int(h*.78))))
    im.thumbnail((2400,2400),Image.Resampling.LANCZOS)
    im=ImageOps.autocontrast(ImageOps.grayscale(im))
    buf=io.BytesIO();im.save(buf,format="PNG")
    try:
        r=subprocess.run([executable(),"stdin","stdout","-l",language,"--psm","6" if center_crop else "11"],input=buf.getvalue(),capture_output=True,check=True,timeout=45)
    except (OSError,subprocess.SubprocessError) as exc: raise RuntimeError("OCR failed or timed out. Try a clearer close-up.") from exc
    text=r.stdout.decode("utf-8",errors="replace").strip()[:6000]
    return {"text":text,"language":language,**extract(text),"verified":False}

"""Human-readable care labels and conservative, user-confirmed wash checks."""
import re

LABELS = """30C 40C 50C 60C 70C 95C DN_bleach DN_dry DN_dry_clean DN_iron DN_steam DN_tumble_dry DN_wash DN_wet_clean DN_wring bleach chlorine_bleach drip_dry drip_dry_in_shade dry_clean dry_clean_any_solvent dry_clean_any_solvent_except_trichloroethylene dry_clean_low_heat dry_clean_no_steam dry_clean_petrol_only dry_clean_reduced_moisture dry_clean_short_cycle dry_flat hand_wash iron iron_high iron_low iron_medium line_dry line_dry_in_shade machine_wash_delicate machine_wash_normal machine_wash_permanent_press natural_dry non_chlorine_bleach shade_dry steam tumble_dry_high tumble_dry_low tumble_dry_medium tumble_dry_no_heat tumble_dry_normal wet_clean wring""".split()

def key(raw):
    return re.sub(r"[\s-]+", "_", str(raw).strip()).lower().replace("°", "")

# Known class names are interpreted by name, never by guessed numeric class ID.
LOOKUP = {key(x): x for x in LABELS}
INFO = {}
def add(name, title, group, detail):
    INFO[key(name)] = {"title": title, "category": group, "instruction": detail, "known": True}

for t in (30,40,50,60,70,95):
    add(f"{t}C",f"Wash at up to {t}°C","Washing",f"Do not exceed {t}°C. Check the label for cycle restrictions.")
for name,title,detail in [
    ("DN_wash","Do not wash","Do not wash in water. Follow the original label."),
    ("hand_wash","Hand wash","Wash by hand only; check the exact temperature on the label."),
    ("machine_wash_normal","Normal wash cycle","Use the normal machine cycle within the label's temperature limit."),
    ("machine_wash_delicate","Delicate wash cycle","Use a gentle machine cycle within the label's temperature limit."),
    ("machine_wash_permanent_press","Permanent press cycle","Use a reduced-agitation permanent press cycle."),
    ("DN_wring","Do not wring","Do not twist or wring the garment."),
    ("wring","Wringing symbol","Check the original label for exact wringing instructions."),
]: add(name,title,"Washing",detail)
for name,title,detail in [
    ("DN_bleach","Do not bleach","Do not use bleach."),
    ("bleach","Bleaching allowed","Bleaching may be permitted; follow the original label."),
    ("chlorine_bleach","Chlorine bleach symbol","Check the original label before using chlorine bleach."),
    ("non_chlorine_bleach","Non-chlorine bleach only","Use only non-chlorine bleach when needed."),
]: add(name,title,"Bleaching",detail)
for name,title,detail in [
    ("DN_dry","Do not dry","Check the label for the required alternative drying method."),
    ("DN_tumble_dry","Do not tumble dry","Do not use a tumble dryer."),
    ("tumble_dry_low","Tumble dry low","Use low dryer heat."),
    ("tumble_dry_medium","Tumble dry medium","Do not exceed medium dryer heat."),
    ("tumble_dry_high","Tumble dry high","High dryer heat may be allowed; verify the label."),
    ("tumble_dry_normal","Tumble dry allowed","Check the permitted heat setting on the label."),
    ("tumble_dry_no_heat","Tumble dry without heat","Use an unheated air cycle."),
    ("dry_flat","Dry flat","Lay the garment flat to dry."),
    ("drip_dry","Drip dry","Allow water to drip out naturally."),
    ("drip_dry_in_shade","Drip dry in shade","Allow the garment to drip dry away from sun."),
    ("line_dry","Line dry","Hang the garment on a line to dry."),
    ("line_dry_in_shade","Line dry in shade","Hang to dry away from direct sunlight."),
    ("natural_dry","Natural drying","Check the specified air-drying method."),
    ("shade_dry","Dry in shade","Dry away from direct sunlight."),
]: add(name,title,"Drying",detail)
for name,title,detail in [
    ("DN_iron","Do not iron","Do not iron this garment."),
    ("iron","Ironing allowed","Check the permitted heat setting on the label."),
    ("iron_low","Iron on low heat","Use a low iron temperature; verify the label."),
    ("iron_medium","Iron on medium heat","Do not exceed the medium setting."),
    ("iron_high","Iron on high heat","High heat may be permitted; verify the label."),
    ("DN_steam","Do not steam","Avoid steam treatment."),
    ("steam","Steam symbol","Check the original label before steaming."),
]: add(name,title,"Ironing",detail)
for name,title,detail in [
    ("DN_dry_clean","Do not dry clean","Do not dry clean this garment."),
    ("DN_wet_clean","Do not professional wet clean","Do not use professional wet cleaning."),
    ("dry_clean","Professional dry cleaning","Consult a professional cleaner for the specified process."),
    ("dry_clean_any_solvent","Dry clean: any solvent symbol","Show the original label to a professional cleaner."),
    ("dry_clean_any_solvent_except_trichloroethylene","Dry clean: P symbol","Show the original label to a professional cleaner; check cycle restrictions."),
    ("dry_clean_petrol_only","Dry clean: petroleum solvent symbol","Show the original label to a professional cleaner."),
    ("dry_clean_low_heat","Dry cleaning: low heat","Show the original label to a professional cleaner."),
    ("dry_clean_no_steam","Dry cleaning: no steam","Show the original label to a professional cleaner."),
    ("dry_clean_reduced_moisture","Dry cleaning: reduced moisture","Show the original label to a professional cleaner."),
    ("dry_clean_short_cycle","Dry cleaning: short cycle","Show the original label to a professional cleaner."),
    ("wet_clean","Professional wet cleaning","Consult a professional cleaner."),
]: add(name,title,"Professional care",detail)

def describe(raw):
    return INFO.get(key(raw), {"title": str(raw).replace("_"," "), "category":"Unmapped",
        "instruction":"Unknown class. Check the original care label; no recommendation is inferred.", "known":False})

def catalog(names=()):
    return [{"class_name": n, **describe(n)} for n in dict.fromkeys([*LABELS,*names])]

def recorded_keys(item):
    """Confirmed written prohibitions are extra constraints, never extra permissions.
    This is a small literal phrase list, not general OCR translation or interpretation.
    """
    labels={key(x) for x in item["symbols"]}
    if item.get("confirmed"):
        text=str(item.get("label_text","")).casefold()
        # Compact spaces/newlines; do not strip punctuation or guess missing OCR letters.
        compact=re.sub(r"\s+","",text)
        for raw,phrases in [
            ("dn_wash",("donotwash","不可水洗","禁止水洗")),
            ("dn_bleach",("donotbleach","不可漂白","禁止漂白")),
            ("dn_tumble_dry",("donottumbledry","不可烘乾","禁止烘乾")),
            ("dn_iron",("donotiron","不可熨燙","禁止熨燙")),
            ("dn_dry_clean",("donotdryclean","不可乾洗","禁止乾洗")),
        ]:
            if any(phrase in compact for phrase in phrases): labels.add(raw)
    return labels

def wash_check(items):
    """Only user-confirmed labels enter this check; never claim universal compatibility."""
    if len(items)<2:
        return {"status":"review","title":"Select at least two garments","notes":[]}
    notes, blockers, unresolved = [], [], []
    limits, cycles, colors = [],[],set()
    for g in items:
        name=g["name"]; labels=recorded_keys(g)
        if not g.get("confirmed"):
            unresolved.append(f"{name}: label not confirmed.")
        if any(k not in INFO for k in labels):
            unresolved.append(f"{name}: unrecognized symbol requires review.")
        if "dn_wash" in labels: blockers.append(f"{name}: do not wash in water.")
        if "hand_wash" in labels: blockers.append(f"{name}: hand wash only; exclude from a shared machine load.")
        temp=[int(k[:-1]) for k in labels if re.fullmatch(r"(30|40|50|60|70|95)c",k)]
        if temp: limits.append(min(temp))
        else: unresolved.append(f"{name}: maximum wash temperature not specified.")
        cycle=[k for k in ("machine_wash_normal","machine_wash_permanent_press","machine_wash_delicate") if k in labels]
        if len(cycle)>1 or len(temp)>1: unresolved.append(f"{name}: multiple wash settings; check for conflicting symbols.")
        if cycle: cycles.extend(cycle)
        else: unresolved.append(f"{name}: wash cycle not confirmed by a symbol. Check any bars beneath the wash tub.")
        color=g.get("color","unknown")
        if color=="unknown": unresolved.append(f"{name}: color group not specified.")
        else: colors.add(color)
        if "dn_bleach" in labels: notes.append(f"{name}: do not use bleach.")
        if "dn_tumble_dry" in labels: notes.append(f"{name}: do not tumble dry; handle separately after washing.")
        if "dry_flat" in labels: notes.append(f"{name}: dry flat.")
        if "dn_dry" in labels: notes.append(f"{name}: do not dry; verify the printed alternative.")
        if "dn_iron" in labels: notes.append(f"{name}: do not iron.")
        if "dn_steam" in labels: notes.append(f"{name}: do not steam.")
        if "dn_dry_clean" in labels: notes.append(f"{name}: do not dry clean.")
        if "dn_wring" in labels: notes.append(f"{name}: do not wring.")
    if len(colors)>1: blockers.append("Different confirmed color groups: separate the wash loads to reduce dye transfer.")
    if limits and len(limits)==len(items): notes.insert(0,f"Shared temperature ceiling: {min(limits)}°C (not a guaranteed suitable setting).")
    if cycles:
        for k,title in [("machine_wash_delicate","Delicate"),("machine_wash_permanent_press","Permanent press"),("machine_wash_normal","Normal")]:
            if k in cycles:
                notes.append(f"Most restrictive recorded cycle: {title}. Verify fabric and cycle compatibility.")
                break
    if blockers: status,title="separate","Separate these garments"
    elif unresolved: status,title="review","More information needed"
    else: status,title="conditional","No conflict in the checked rules"
    notes.extend(["Check fabric, dye fastness, stains, garment construction and all printed instructions before washing."])
    return {"status":status,"title":title,"notes":[*blockers,*unresolved,*notes]}

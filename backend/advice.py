"""Conservative decision support; no inferred permission from absent symbols."""
import re
from .care import recorded_keys, INFO

def facts(item):
    labels=recorded_keys(item)
    temps=[int(k[:-1]) for k in labels if re.fullmatch(r"(30|40|50|60|70|95)c",k)]
    cycles=[k for k in ("machine_wash_normal","machine_wash_permanent_press","machine_wash_delicate") if k in labels]
    return labels,temps,cycles

def garment_advice(item):
    l,t,c=facts(item); steps=[]; warnings=[]
    if "dn_wash" in l:
        headline="This one is not joining the wash party."
        warnings.append("Do not wash in water. Follow the exact professional-care instructions, if any.")
    elif "hand_wash" in l:
        headline="A spa day, not a spin class."
        steps.append("Hand wash only; verify water temperature on the printed label.")
    elif t:
        headline="Keep it cool, keep it looking good."
        steps.append(f"Never exceed {min(t)}°C. Verify agitation and any printed restrictions.")
    else:
        headline="Let's read the fine print first."
        warnings.append("Water temperature is not recorded. Check the original label.")
    if c and "dn_wash" not in l and "hand_wash" not in l:
        for x in c: steps.append(INFO[x]["instruction"])
    if len(c)>1 or len(t)>1: warnings.append("Conflicting wash symbols: inspect the original label before acting.")
    if "dn_bleach" in l: warnings.append("Bleach is off the guest list: do not bleach.")
    if "dn_tumble_dry" in l: warnings.append("Skip the dryer. Follow the printed drying method.")
    if "dry_flat" in l: steps.append("Give it a lie-down: dry flat.")
    if "dn_iron" in l: warnings.append("Put the iron away: do not iron.")
    if not item.get("material"): warnings.append("Material is not recorded; do not infer it from the photo.")
    if any(x not in INFO for x in l): warnings.append("Unmapped symbols need manual review.")
    return {"headline":headline,"steps":steps,"warnings":warnings}

def pairings(items):
    """Suggest potential same-color, same-cycle loads; requires complete recorded wash facts."""
    groups={}; excluded=[]
    for g in items:
        l,t,c=facts(g)
        if not g.get("confirmed") or "dn_wash" in l or "hand_wash" in l or len(t)!=1 or len(c)!=1 or g.get("color") not in ("light","dark") or any(x not in INFO for x in l):
            excluded.append({"id":g["id"],"name":g["name"],"reason":"Hand-only, prohibited, or missing/conflicting care information. Review separately."});continue
        groups.setdefault((g["color"],c[0]),[]).append(g)
    loads=[]
    for (color,cycle),group in groups.items():
        if len(group)<2: excluded.extend({"id":g["id"],"name":g["name"],"reason":"No matching confirmed color/cycle group yet."} for g in group);continue
        loads.append({"name":f"{color.title()} garments · {INFO[cycle]['title']}","ids":[g["id"] for g in group],"garments":[g["name"] for g in group],"temperature_ceiling":min(facts(g)[1][0] for g in group),"status":"candidate"})
    return {"groups":loads,"separate":excluded,"note":"Potential groups only. Check fabric, dye fastness and printed instructions before combining."}

PROGRAMS={
    "cotton":("Cotton","Often intended for durable cotton items. Actual temperature, spin and agitation vary by machine."),
    "synthetics":("Synthetics","Often uses a reduced-agitation program for synthetic items. Check the appliance manual."),
    "delicate":("Delicates","Designed to reduce mechanical action, but does not override hand-wash-only labels."),
    "wool":("Wool","A machine wool program is not automatically safe for hand-wash-only wool."),
    "eco":("Eco","Energy-oriented settings differ by appliance and may use long cycles. Do not infer a safe water temperature from the name."),
    "quick":("Quick wash","Shorter programs are not necessarily gentle or cool."),
    "other":("Other / unknown","Consult the actual appliance manual and enter its limits below.")
}
def machine_check(items,program,temperature,cycle,bleach,drying):
    """Check explicitly chosen settings, not guessed program properties."""
    risks=[]; unknown=[]; notes=[]
    order={"delicate":0,"permanent_press":1,"normal":2}
    for g in items:
        name=g["name"]; l,t,c=facts(g)
        if not g.get("confirmed"): unknown.append(f"{name}: care label not reviewed.")
        if "dn_wash" in l: risks.append(f"{name}: water washing is prohibited.")
        if "hand_wash" in l: risks.append(f"{name}: hand wash only; do not use a machine program.")
        if temperature is None or not t: unknown.append(f"{name}: verify actual water temperature and label ceiling.")
        elif temperature>min(t): risks.append(f"{name}: selected {temperature}°C exceeds {min(t)}°C; shrinkage or damage may result.")
        if len(t)>1 or len(c)>1: unknown.append(f"{name}: conflicting wash symbols.")
        if cycle=="unknown" or not c: unknown.append(f"{name}: confirm permitted agitation and actual machine cycle.")
        elif order[cycle]>min(order[x.removeprefix("machine_wash_")] for x in c): risks.append(f"{name}: selected agitation is stronger than its recorded cycle; deformation or wear may result.")
        if bleach:
            if "dn_bleach" in l: risks.append(f"{name}: bleaching is prohibited.")
            else: unknown.append(f"{name}: check bleach type and permission; MDA does not verify chemical compatibility.")
        if drying.startswith("tumble"):
            if "dn_tumble_dry" in l or "dn_dry" in l or "dry_flat" in l: risks.append(f"{name}: selected tumble drying conflicts with recorded drying instructions.")
            allowed={"tumble_dry_no_heat":0,"tumble_dry_low":1,"tumble_dry_medium":2,"tumble_dry_high":3}
            limits=[v for k,v in allowed.items() if k in l]
            actual={"tumble_no_heat":0,"tumble_low":1,"tumble_medium":2,"tumble_high":3}[drying]
            if limits and actual>min(limits): risks.append(f"{name}: dryer heat exceeds the recorded limit.")
            if not limits and not ("dn_tumble_dry" in l or "dn_dry" in l or "dry_flat" in l): unknown.append(f"{name}: dryer heat permission is not recorded.")
        if any(x not in INFO for x in l): unknown.append(f"{name}: unrecognized symbol.")
    if len({g.get("color") for g in items if g.get("color")!="unknown"})>1: risks.append("Mixed light and dark color groups: possible dye transfer.")
    if any(g.get("color","unknown")=="unknown" for g in items): unknown.append("Color group information is incomplete.")
    state="separate" if risks else "review" if unknown else "conditional"
    title={"separate":"Pause that wash party!","review":"A little detective work first.","conditional":"No conflict in the checked settings."}[state]
    return {"status":state,"title":title,"program":PROGRAMS[program][0],"explanation":PROGRAMS[program][1],
            "risks":risks,"unknown":unknown,"notes":["Confirm the actual program settings in the machine manual. This is not direct machine control or a safety guarantee."]}

STAINS={
    "coffee":("Coffee / tea","Coffee on your shirt? Let's not make it a permanent feature."),
    "food":("Food / sauce","Dinner belongs on the plate, not on your favorite top."),
    "oil":("Oil / grease","Grease is stubborn. Slow and steady beats a harsh treatment."),
    "mud":("Mud / dirt","A little adventure doesn't have to become a permanent souvenir."),
    "ink":("Ink","This is one autograph you probably don't want to keep."),
    "unknown":("Not sure","Mystery stain? Let's avoid making it worse.")
}
def stain_guide(item,stain):
    l,t,c=facts(item); label,headline=STAINS[stain]
    warnings=["Do not apply heat, bleach or stain-removal chemicals based only on this guide. Follow the label and product instructions."]
    if "dn_wash" in l or any(f in str(item.get("material","")).casefold() for f in ("silk","wool","cashmere","leather","suede","絲","羊毛")) or not (t or c or "hand_wash" in l) or not item.get("material") or not item.get("confirmed") or any(x not in INFO for x in l) or len(t)>1 or len(c)>1 or stain in ("ink","unknown"):
        return {"status":"review","headline":headline,"steps":["Avoid rubbing or treating the stain until you verify the fabric and care instructions.","Ask a professional cleaner for advice if the material or stain is uncertain."],"warnings":warnings}
    steps=["If fresh, gently lift loose residue with a clean cloth; avoid rubbing.","Check printed instructions before using water or detergent. Test any permitted treatment on a hidden area."]
    if "hand_wash" in l: steps.append("Hand wash only when the label permits the treatment; no machine cycle.")
    else: steps.append("Choose a label-permitted wash process only after the treatment instructions are confirmed.")
    if "dn_bleach" in l: warnings.append("This garment explicitly prohibits bleach.")
    if "dn_tumble_dry" in l: warnings.append("Do not tumble dry.")
    return {"status":"conditional","headline":headline,"steps":steps,"warnings":warnings}

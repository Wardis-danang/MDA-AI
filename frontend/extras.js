"use strict";
const programInfo={
 cotton:"Often intended for durable cotton. Actual temperature, spin and agitation vary by appliance.",
 synthetics:"Often uses reduced agitation, but check your specific appliance manual.",
 delicate:"Gentler action does not override a hand-wash-only label.",
 wool:"A wool machine program is not automatically suitable for hand-wash-only garments.",
 eco:"Energy-oriented cycles may be long. Confirm actual temperature and agitation in the manual.",
 quick:"A short cycle is not necessarily gentle or cool.",
 other:"Check the appliance manual and enter the actual settings."
};
async function checkOCR(){
 try{const s=await api("/api/ocr/status");$("ocr-status").textContent=s.available?"Local OCR · "+s.languages.filter(x=>["eng","chi_tra"].includes(x)).join(" / "):s.message;}
 catch(e){$("ocr-status").textContent="OCR unavailable. Enter label text manually.";}
}
$("ocr-button").addEventListener("click",async()=>{
 if(!selected||busy||ocrBusy)return;ocrBusy=true;controls();message("ocr-result","Reading printed characters…");
 const data=new FormData();data.append("file",selected);data.append("language",$("ocr-lang").value);data.append("center_crop",$("ocr-crop").checked);
 try{const d=await api("/api/ocr",{method:"POST",body:data});$("label-text").value=d.text;
   const lines=[];if(d.material_candidates.length)lines.push("Possible material: "+d.material_candidates.join(", ")+". Verify before entering it below.");
   if(d.instruction_candidates.length)lines.push("Possible text cues: "+d.instruction_candidates.join("; ")+". Verify against the printed label.");
   message("ocr-result",d.text?lines.join(" ")||"Text extracted. Compare it with the printed label.":"No text recognized. Try a closer image or enter text manually.");
   if(!$("review-panel").hidden){$("confirmed").checked=false;controls();}
   else {populateSelect();renderReview();}
   if(d.material_candidates.length&&!$("garment-material").value)$("garment-material").value=d.material_candidates.join(", ");
 }catch(e){message("ocr-result",e.message);}
 finally{ocrBusy=false;controls();}
});
$("garment-photo").addEventListener("change",async e=>{
 const f=e.target.files?.[0];if(!f)return;
 if(f.size>15*1024*1024||!["image/jpeg","image/png","image/webp"].includes(f.type)){message("save-error","Choose a JPG, PNG or WEBP photo up to 15 MB.");return;}
 const token=++photoToken;const url=URL.createObjectURL(f);
 try{const im=new Image();im.src=url;await im.decode();const canvas=document.createElement("canvas");const scale=Math.min(1,640/Math.max(im.naturalWidth,im.naturalHeight));canvas.width=Math.max(1,Math.round(im.naturalWidth*scale));canvas.height=Math.max(1,Math.round(im.naturalHeight*scale));const ctx=canvas.getContext("2d");ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(im,0,0,canvas.width,canvas.height);const data=canvas.toDataURL("image/jpeg",.78);
 if(token!==photoToken)return;
 if(data.length>400000)throw Error("Garment photo thumbnail is too large.");
 garmentPhoto=data;$("garment-photo-note").textContent="Garment photo ready to save.";$("confirmed").checked=false;controls();
 }catch(err){message("save-error",err.message||"Could not read garment photo.");}
 finally{URL.revokeObjectURL(url);}
});
function editGarment(g){
 if(busy||ocrBusy)return;reset();editingId=g.id;review=[...g.symbols];
 $("garment-name").value=g.name;$("garment-material").value=g.material||"";$("garment-type").value=g.garment_type||"other";$("garment-color").value=g.color;$("garment-notes").value=g.notes||"";$("label-text").value=g.label_text||"";garmentPhoto=g.photo||"";
 $("garment-photo-note").textContent=garmentPhoto?"Existing garment photo retained. Choose another to replace.":"Add an optional garment photo.";
 $("cancel-edit").hidden=false;$("save-garment").firstChild.textContent="Update garment ";populateSelect();renderReview();navigate("scanner");setTimeout(()=>$("review-panel").scrollIntoView({behavior:"smooth"}),100);
}
$("cancel-edit").addEventListener("click",()=>{reset();navigate("wardrobe");});
$("wardrobe-search").addEventListener("input",renderWardrobe);
function renderAdvice(host,d){
 host.className="plan-output "+(d.status||"review");host.replaceChildren(node("h3","",d.title||d.headline));
 if(d.explanation)host.append(node("p","muted",d.explanation));
 for(const [label,values] of [["Warnings",d.risks],["Needs your review",d.unknown],["Care steps",d.steps],["Important",d.warnings],["Notes",d.notes]]){
  if(!values?.length)continue;host.append(node("h4","",label));const ul=node("ul");for(const v of values)ul.append(node("li","",v));host.append(ul);
 }
}
$("get-pairings").addEventListener("click",async()=>{
 const host=$("pairings-result");host.textContent="Finding potential loads…";$("get-pairings").disabled=true;
 try{const d=await api("/api/pairings");host.replaceChildren(node("p","muted",d.note));
 if(!d.groups.length)host.append(node("p","small","No complete pairings yet. Add reviewed temperatures, cycles and color groups."));
 for(const g of d.groups){const card=node("div","pairing-card");card.append(node("h3","",g.name),node("p","muted",g.garments.join(" · ")),node("p","small","Recorded temperature ceiling: "+g.temperature_ceiling+"°C"));const b=node("button","outline","Review this load");b.addEventListener("click",()=>{loadSelection=new Set(g.ids);renderPlan();$("plan-items").scrollIntoView({behavior:"smooth"});});card.append(b);host.append(card);}
 if(d.separate.length){host.append(node("h3","","Review separately"));for(const g of d.separate)host.append(node("p","small",g.name+": "+g.reason));}
 }catch(e){host.textContent=e.message;}finally{$("get-pairings").disabled=false;}
});
function renderStainChoices(){
 const select=$("stain-garment"),prev=select.value;select.replaceChildren(new Option("Choose a saved garment",""));for(const g of garments)select.append(new Option(g.name,g.id));if(garments.some(g=>g.id===prev))select.value=prev;$("stain-run").disabled=!select.value;
}
$("stain-garment").addEventListener("change",()=>{$("stain-run").disabled=!$("stain-garment").value;$("stain-result").className="result-placeholder";$("stain-result").textContent="Get a fresh rescue plan for this garment.";});$("stain-kind").addEventListener("change",()=>{$("stain-result").className="result-placeholder";$("stain-result").textContent="Stain changed. Get a fresh plan.";});
$("stain-run").addEventListener("click",async()=>{
 const id=$("stain-garment").value,stain=$("stain-kind").value;if(!id)return;$("stain-run").disabled=true;
 try{const d=await api("/api/stain-guide",json("POST",{id,stain}));if(id===$("stain-garment").value&&stain===$("stain-kind").value)renderAdvice($("stain-result"),d);}
 catch(e){$("stain-result").textContent=e.message;}finally{$("stain-run").disabled=!$("stain-garment").value;}
});
function clearMachine(){
 $("program-explanation").textContent=programInfo[$("machine-program").value];$("machine-result").className="result-placeholder";$("machine-result").textContent="Choose garments and check the current settings.";$("machine-run").disabled=machineSelection.size<1;
}
function renderMachineChoices(){
 machineSelection=new Set([...machineSelection].filter(id=>garments.some(g=>g.id===id)));
 const host=$("machine-items");host.replaceChildren(node("h3","","Select garments"));
 if(!garments.length)host.append(node("p","small","Save a garment first."));
 for(const g of garments){const label=node("label","plan-item"),check=node("input");check.type="checkbox";check.checked=machineSelection.has(g.id);check.addEventListener("change",()=>{if(check.checked)machineSelection.add(g.id);else machineSelection.delete(g.id);clearMachine();});const text=node("span","",g.name);text.append(node("small","",g.material||"Material not recorded"));label.append(check,text);host.append(label);}
 clearMachine();
}
["machine-program","machine-temp","machine-cycle","machine-drying","machine-bleach"].forEach(id=>$(id).addEventListener("input",clearMachine));
function machinePayload(){return {ids:[...machineSelection],program:$("machine-program").value,temperature:$("machine-temp").value===""?null:Number($("machine-temp").value),cycle:$("machine-cycle").value,bleach:$("machine-bleach").checked,drying:$("machine-drying").value};}
$("machine-run").addEventListener("click",async()=>{
 const data=machinePayload();if(!data.ids.length)return;
 if(data.temperature!==null&&(!Number.isInteger(data.temperature)||data.temperature<0||data.temperature>100)){$("machine-result").textContent="Enter an actual temperature between 0 and 100°C, or leave it blank.";return;}
 $("machine-run").disabled=true;
 try{const d=await api("/api/machine-check",json("POST",data));if(JSON.stringify(data)===JSON.stringify(machinePayload()))renderAdvice($("machine-result"),d);}
 catch(e){$("machine-result").textContent=e.message;}
 finally{$("machine-run").disabled=machineSelection.size<1;}
});
let stainURL=null;
$("stain-photo").addEventListener("change",e=>{
 const f=e.target.files?.[0];if(!f)return;
 if(stainURL)URL.revokeObjectURL(stainURL);stainURL=URL.createObjectURL(f);$("stain-preview").src=stainURL;$("stain-preview").hidden=false;
});
$("machine-photo").addEventListener("change",()=>{$("machine-read").disabled=!$("machine-photo").files.length;message("machine-text");});
$("machine-read").addEventListener("click",async()=>{
 const f=$("machine-photo").files[0];if(!f)return;$("machine-read").disabled=true;message("machine-text","Reading panel text…");
 const data=new FormData();data.append("file",f);data.append("language","eng");
 try{const out=await api("/api/ocr",{method:"POST",body:data});message("machine-text",out.text?out.text+"\n\nVerify these characters. Then select the program yourself.":"No text recognized. Select the program manually.");}
 catch(e){message("machine-text",e.message);}finally{$("machine-read").disabled=!$("machine-photo").files.length;}
});
$("preview-advice").addEventListener("click",async()=>{
 if($("preview-advice").disabled)return;
 const data={name:$("garment-name").value.trim(),color:$("garment-color").value,symbols:[...review],notes:$("garment-notes").value,material:$("garment-material").value.trim(),garment_type:$("garment-type").value,label_text:$("label-text").value.trim(),confirmed:true};
 $("preview-advice").disabled=true;
 try{const d=await api("/api/care-advice",json("POST",data));if(!$("confirmed").checked)return;
 const target=$("draft-advice");target.hidden=false;renderAdvice(target,{title:d.headline,steps:d.steps,warnings:d.warnings,status:d.warnings.length?"review":"conditional"});
 }catch(e){message("draft-advice",e.message);}finally{controls();}
});
init();

"use strict";
const $=id=>document.getElementById(id);
const node=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;};
let catalog=[],selected=null,result=null,previewURL=null,busy=false,review=[],garments=[],loadSelection=new Set(),activePage="scanner",toastTimer,editingId=null,garmentPhoto="",ocrBusy=false,photoToken=0,machineSelection=new Set();
const lookup=raw=>catalog.find(s=>s.class_name===raw)||result?.detections.find(s=>s.class_name===raw)||{title:raw.replaceAll("_"," "),category:"Unmapped",instruction:"Check the original label."};
function message(id,text=""){const el=$(id);el.textContent=text;el.hidden=!text;}
function toast(text){message("toast",text);clearTimeout(toastTimer);toastTimer=setTimeout(()=>message("toast"),3000);}
async function api(url,opts){const res=await fetch(url,opts);const data=await res.json().catch(()=>null);if(!res.ok)throw new Error(typeof data?.detail==="string"?data.detail:"Request failed ("+res.status+").");return data;}
function json(method,data){return {method,headers:{"Content-Type":"application/json"},body:JSON.stringify(data)};}
async function health(){
  const el=$("status");el.classList.remove("ready");el.lastElementChild.textContent="Checking model…";
  try{const h=await api("/api/health");if(h.status==="ready"){el.classList.add("ready");el.lastElementChild.textContent=`RT-DETR · ${h.device}`;message("model-message");}
  else{el.lastElementChild.textContent=h.status==="missing_model"?"Model not connected":"Model unavailable";message("model-message",h.message||"Check the AI server.");}}
  catch(e){el.lastElementChild.textContent="Server unavailable";message("model-message",e.message);}
}
$("status").addEventListener("click",health);
function showPage(page){
  if(!["scanner","wardrobe","compatibility","guide","stain","machine"].includes(page))page="scanner";
  activePage=page;
  document.querySelectorAll(".page").forEach(el=>el.hidden=el.id!==page);
  document.querySelectorAll(".navlink").forEach(b=>{b.classList.toggle("active",b.dataset.page===page); b.setAttribute("aria-current",b.dataset.page===page?"page":"false");});
  if(["wardrobe","compatibility","stain","machine"].includes(page))refreshWardrobe();
  if(page==="guide")renderGuide();
  window.scrollTo({top:0,behavior:"instant"});
}
function navigate(page){if(location.hash==="#"+page)showPage(page);else location.hash=page;}
document.querySelectorAll("[data-page]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.page)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.go)));
window.addEventListener("hashchange",()=>showPage(location.hash.slice(1)));
document.querySelector(".hero-link").addEventListener("click",e=>{e.preventDefault();$("workspace").scrollIntoView({behavior:"smooth"});});
function controls(){
   $("scan-button").disabled=busy||ocrBusy||!selected;$("manual").disabled=busy||ocrBusy||!selected;$("reset").disabled=busy||ocrBusy; $("ocr-button").disabled=busy||ocrBusy||!selected; $("ocr-lang").disabled=ocrBusy; $("busy-overlay").hidden=!busy;
  $("file").disabled=busy||ocrBusy;$("camera").disabled=busy||ocrBusy;$("original-mode").disabled=busy;$("confidence").disabled=busy;$("enhance-dark").disabled=busy;
  document.querySelectorAll(".sample").forEach(b=>b.disabled=busy||ocrBusy);
  $("scan-button").firstChild.textContent=busy?"Scanning… ":"Scan label ";
  $("confirmed").disabled=busy;$("add-symbol").disabled=busy;
  $("save-garment").disabled=busy||ocrBusy||!review.length||!$("confirmed").checked||!$("garment-name").value.trim();$("preview-advice").disabled=$("save-garment").disabled;if(!$("confirmed").checked)$("draft-advice").hidden=true;
}
function resetReview(){
  result=null;review=[];$("confirmed").checked=false;$("review-panel").hidden=true;
  $("detection-list").replaceChildren();$("result-placeholder").hidden=false;$("result-meta").textContent="No scan result";
  $("result-count").textContent="—";$("low-count").textContent="—";$("scan-speed").textContent="—";$("scan-device").textContent="Model inference";$("result-placeholder").querySelector("h3").textContent="Ready to read your label";$("result-placeholder").querySelector("p").textContent="Choose a photo and scan it. Check each result against the printed label.";$("boxes").replaceChildren();message("save-error");controls();
}
function reset(){
  if(busy||ocrBusy)return;if(previewURL)URL.revokeObjectURL(previewURL);previewURL=null;selected=null;
  $("file").value="";$("camera").value="";$("photo").removeAttribute("src");$("photo-info").textContent="";
  $("preview").hidden=true;$("preview-controls").hidden=true;$("empty-preview").hidden=false;
  $("garment-name").value="";$("garment-color").value="unknown";$("garment-notes").value="";$("garment-material").value="";$("garment-type").value="other";$("label-text").value="";message("ocr-result");$("photo-hint").textContent="Select a care label to get started.";$("result-meta").textContent="No image selected";editingId=null;garmentPhoto="";photoToken++;$("garment-photo").value="";$("garment-photo-note").textContent="Add a photo of the garment itself.";$("cancel-edit").hidden=true;$("save-garment").firstChild.textContent="Save to wardrobe ";
  resetReview();$("result-meta").textContent="No image selected";message("scan-error");controls();
}
function selectFile(file){
  if(busy||ocrBusy||!file)return;
  if(file.size>15*1024*1024||!["image/jpeg","image/png","image/webp"].includes(file.type)){
    message("scan-error","Choose a JPG, PNG or WEBP image up to 15 MB.");return;
  }
  reset();selected=file;previewURL=URL.createObjectURL(file);$("photo").src=previewURL;
  $("preview").hidden=false;$("preview-controls").hidden=false;$("empty-preview").hidden=true;
  $("photo-info").textContent=file.name;$("photo-hint").textContent="Image ready to scan.";controls();
}
$("file").addEventListener("change",e=>selectFile(e.target.files[0]));$("camera").addEventListener("change",e=>selectFile(e.target.files[0]));
$("reset").addEventListener("click",reset);
["dragenter","dragover","dragleave","drop"].forEach(event=>$("drop").addEventListener(event,e=>{e.preventDefault();$("drop").classList.toggle("drag",event==="dragenter"||event==="dragover");if(event==="drop")selectFile(e.dataTransfer.files[0]);}));
document.querySelectorAll(".sample").forEach(b=>b.addEventListener("click",async()=>{
  if(busy||ocrBusy)return;try{const res=await fetch("assets/"+b.dataset.sample+".webp");if(!res.ok)throw Error("Sample unavailable.");
  selectFile(new File([await res.blob()],b.dataset.sample+".webp",{type:"image/webp"}));}catch(e){message("scan-error",e.message);}
}));
$("confidence").addEventListener("input",()=>{$("confidence-value").textContent=$("confidence").value+"%";});
$("show-boxes").addEventListener("change",()=>{$("boxes").hidden=!$("show-boxes").checked;});
$("photo").addEventListener("error",()=>message("scan-error","This image cannot be displayed."));
function renderBoxes(){
  const host=$("boxes");host.replaceChildren();
  for(const d of result?.detections||[]){
    const [x1,y1,x2,y2]=d.box;const box=node("div","box-marker"+(d.confidence<.5?" low":""));
    Object.assign(box.style,{left:x1*100+"%",top:y1*100+"%",width:(x2-x1)*100+"%",height:(y2-y1)*100+"%"});
    box.append(node("b","",d.id));host.append(box);
  }host.hidden=!$("show-boxes").checked;
}
function renderResult(){
  $("result-placeholder").hidden=!!result?.detections.length;
  $("result-count").textContent=result.detections.length;$("low-count").textContent=result.detections.filter(d=>d.confidence<.5).length;$("scan-speed").textContent=(result.processing_ms/1000).toFixed(2)+" s";$("scan-device").textContent=result.device+" · RT-DETR";
  $("result-meta").textContent=`${result.device} · ${(result.processing_ms/1000).toFixed(2)} s · ${result.enhanced?"Enhanced":"Original"} image`;
  $("detection-list").replaceChildren();
  if(!result.detections.length){
    $("result-placeholder").querySelector("h3").textContent="No symbols detected";
    $("result-placeholder").querySelector("p").textContent="Try a closer, clearer photo or review the symbols manually.";
  }
  for(const d of result.detections){
    const row=node("div","detection"),desc=node("div","");
    desc.append(node("div","det-name",d.title),node("p","det-desc",d.instruction),node("p","tiny",d.class_name+" · "+d.category));
    row.append(node("span","index",d.id),desc,node("span","score"+(d.confidence<.5?" low":""),Math.round(d.confidence*100)+"%"));$("detection-list").append(row);
  }
  $("photo").src=result.image;renderBoxes();
  for(const raw of result.class_names||[])if(!catalog.some(s=>s.class_name===raw))catalog.push({class_name:raw,...lookup(raw)});
  review=[...new Set(result.detections.map(d=>d.class_name))];
  populateSelect();renderReview();
}
$("scan-button").addEventListener("click",async()=>{
  if(!selected||busy||ocrBusy)return;resetReview();busy=true;controls();message("scan-error");
  $("result-placeholder").querySelector("h3").textContent="Scanning your label…";
  $("result-placeholder").querySelector("p").textContent="The local RT-DETR model is analyzing this image.";
  const data=new FormData();data.append("file",selected);data.append("confidence",Number($("confidence").value)/100);data.append("enhance_dark",$("enhance-dark").checked);
  try{result=await api("/api/scan",{method:"POST",body:data});renderResult();}
  catch(e){message("scan-error",e.message);$("result-placeholder").querySelector("h3").textContent="Scan unavailable";$("result-placeholder").querySelector("p").textContent="Check the model connection, or review manually.";}
  finally{busy=false;controls();}
});
function populateSelect(){
  $("symbol-select").replaceChildren(new Option("Choose a symbol",""));
  const groups={};
  for(const s of catalog){
    if(!groups[s.category]){const g=document.createElement("optgroup");g.label=s.category;groups[s.category]=g;$("symbol-select").append(g);}
    groups[s.category].append(new Option(s.title,s.class_name));
  }
}
function renderReview(){
  $("review-panel").hidden=false;$("confirmed").checked=false;$("review-symbols").replaceChildren();
  if(!review.length)$("review-symbols").append(node("p","small","Add the symbols printed on your label."));
  for(const raw of review){const chip=node("span","chip",lookup(raw).title),remove=node("button","","×");remove.type="button";remove.setAttribute("aria-label","Remove "+lookup(raw).title);remove.addEventListener("click",()=>{review=review.filter(s=>s!==raw);renderReview();});chip.append(remove);$("review-symbols").append(chip);}
  controls();
}
$("manual").addEventListener("click",()=>{if(!busy){if(!result)$("result-meta").textContent="Manual review · no AI predictions used";populateSelect();renderReview();$("review-panel").scrollIntoView({block:"nearest",behavior:"smooth"});}});
$("add-symbol").addEventListener("click",()=>{const v=$("symbol-select").value;if(v&&!review.includes(v)){review.push(v);renderReview();}$("symbol-select").value="";});
["garment-name","confirmed"].forEach(id=>$(id).addEventListener("input",controls));
["garment-material","garment-type","garment-color","label-text","garment-notes"].forEach(id=>$(id).addEventListener("input",()=>{$("confirmed").checked=false;controls();}));
$("save-garment").addEventListener("click",async()=>{
  if(busy||ocrBusy||!$("confirmed").checked||!review.length)return;
  busy=true;controls();message("save-error");
  try{
    await api(editingId?"/api/wardrobe/"+encodeURIComponent(editingId):"/api/wardrobe",json(editingId?"PUT":"POST",{name:$("garment-name").value.trim(),color:$("garment-color").value,symbols:review,notes:$("garment-notes").value,material:$("garment-material").value.trim(),garment_type:$("garment-type").value,label_text:$("label-text").value.trim(),photo:garmentPhoto,confirmed:true}));
    toast(editingId?"Care profile updated.":"Garment saved. One less label to remember!");$("confirmed").checked=false;editingId=null;$("cancel-edit").hidden=true;$("save-garment").firstChild.textContent="Save to wardrobe ";navigate("wardrobe");
  }catch(e){message("save-error",e.message);}
  finally{busy=false;controls();}
});
async function refreshWardrobe(){
  try{garments=await api("/api/wardrobe");message("wardrobe-error");$("wardrobe-count").textContent=garments.length;loadSelection=new Set([...loadSelection].filter(id=>garments.some(g=>g.id===id)));renderWardrobe();renderPlan();renderStainChoices();renderMachineChoices();}
  catch(e){message("wardrobe-error",e.message);$("plan-items").replaceChildren(node("p","small",e.message));}
}
function renderWardrobe(){
  const list=$("wardrobe-list");list.replaceChildren();
  if(!garments.length){const card=node("div","panel empty-card");card.append(node("h3","","Your wardrobe is empty"),node("p","","Scan a garment and save its reviewed care symbols."));list.append(card);}
  for(const g of garments.filter(g=>[g.name,g.material,g.garment_type].join(" ").toLowerCase().includes($("wardrobe-search").value.toLowerCase()))){
    const card=node("article","panel garment-card");if(g.photo?.startsWith("data:image/jpeg;base64,")){const im=node("img");im.src=g.photo;im.alt=g.name;card.append(im);}else{card.append(node("div","garment-placeholder",(g.garment_type||"Garment").replace(/^./,x=>x.toUpperCase())));}card.append(node("h3","",g.name),node("p","small",g.color==="unknown"?"Color not specified":g.color==="light"?"Light / white":"Dark / colored"));
    const chips=node("div","chips");for(const raw of g.symbols)chips.append(node("span","chip",lookup(raw).title));card.append(chips);
    if(g.material)card.append(node("p","small",g.material));if(g.notes)card.append(node("p","small",g.notes));if(g.label_text){const det=node("details");det.append(node("summary","small","Recorded label text"),node("p","small",g.label_text));card.append(det);}
    const del=node("button","delete","Remove garment");del.addEventListener("click",async()=>{if(!confirm("Remove "+g.name+" from your wardrobe?"))return;try{await api("/api/wardrobe/"+encodeURIComponent(g.id),{method:"DELETE"});toast("Garment removed.");refreshWardrobe();}catch(e){message("wardrobe-error",e.message);}});
    const actions=node("div","card-actions"),edit=node("button","outline","Edit"),tip=node("button","outline","Care tips");edit.addEventListener("click",()=>editGarment(g));const tips=node("div");tip.addEventListener("click",async()=>{tip.disabled=true;try{const d=await api("/api/wardrobe/"+encodeURIComponent(g.id)+"/advice");renderAdvice(tips,{title:d.headline,steps:d.steps,warnings:d.warnings,status:d.warnings.length?"review":"conditional"});}catch(e){tips.textContent=e.message;}finally{tip.disabled=false;}});actions.append(edit,tip,del);card.append(actions,tips);list.append(card);
  }
}
function renderPlan(){
  const host=$("plan-items");host.replaceChildren();$("check-load").disabled=loadSelection.size<2;
  if(!garments.length)host.append(node("p","small","Save garments to your wardrobe first."));
  for(const g of garments){
    const label=node("label","plan-item"),check=node("input","");check.type="checkbox";check.checked=loadSelection.has(g.id);
    check.addEventListener("change",()=>{if(check.checked)loadSelection.add(g.id);else loadSelection.delete(g.id);$("check-load").disabled=loadSelection.size<2;resetPlan();});
    const text=node("span","",g.name);text.append(node("small","",g.symbols.length+" reviewed symbols · "+g.color));label.append(check,text);host.append(label);
  }
  resetPlan();
}
function resetPlan(){
  const p=$("plan-result");p.className="result-placeholder";p.replaceChildren(node("h3","","Ready to check your load"),node("p","","Select garments and run the check. Verify all printed instructions before washing."));
}
$("check-load").addEventListener("click",async()=>{
  if(loadSelection.size<2)return;
  const ids=[...loadSelection];$("check-load").disabled=true;
  try{const output=await api("/api/compatibility",json("POST",{ids}));if(ids.length!==loadSelection.size||ids.some(x=>!loadSelection.has(x)))return;
    const p=$("plan-result");p.className="plan-output "+output.status;p.replaceChildren(node("h3","",output.status==="separate"?"Not everyone belongs in this wash party.":output.status==="review"?"A little detective work first.":output.title));
    const ul=node("ul","");for(const n of output.notes)ul.append(node("li","",n));p.append(ul);
  }catch(e){$("plan-result").className="notice error";$("plan-result").textContent=e.message;}
  finally{$("check-load").disabled=loadSelection.size<2;}
});
function renderGuide(){
  const q=$("guide-search").value.toLowerCase(),host=$("guide-list");host.replaceChildren();
  for(const s of catalog.filter(s=>[s.title,s.class_name,s.category].join(" ").toLowerCase().includes(q))){
    const item=node("article","guide-item");item.append(node("span","small",s.category),node("h3","",s.title),node("p","",s.instruction),node("p","tiny",s.class_name));host.append(item);
  }if(!host.children.length)host.append(node("p","small","No matching symbols."));
}
$("guide-search").addEventListener("input",renderGuide);
async function init(){controls();showPage(location.hash.slice(1));health();checkOCR();try{catalog=await api("/api/symbols");populateSelect();renderGuide();}catch(e){message("scan-error","Could not load the care guide.");}refreshWardrobe();}


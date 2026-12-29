import React,{useEffect,useState} from 'react';
import {Alert,ActivityIndicator,Image,Linking,Pressable,ScrollView,StatusBar,StyleSheet,Switch,Text,TextInput,View} from 'react-native';
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context';
import Ionicons from '@expo/vector-icons/Ionicons';
import * as api from './src/api';
import {choosePhoto} from './src/photos';

const C={bg:'#101210',panel:'#171A17',ink:'#F2F4EB',muted:'#9CA69B',line:'#30362F',green:'#D6FA76',tint:'#262D1E',warn:'#FFB3A9'};
type Page='scanner'|'wardrobe'|'planner'|'guide';
function Button({title,onPress,disabled=false,secondary=false}:{title:string;onPress:()=>void;disabled?:boolean;secondary?:boolean}){
  return <Pressable accessibilityRole="button" onPress={onPress} disabled={disabled} style={[s.button,secondary&&s.secondary,disabled&&{opacity:.45}]}><Text style={[s.buttonText,secondary&&{color:C.ink}]}>{title}</Text></Pressable>;
}
function Panel({children}:{children:React.ReactNode}){return <View style={s.panel}>{children}</View>;}
function Studio(){
  const [page,setPage]=useState<Page>('scanner'),[photo,setPhoto]=useState<api.Photo|null>(null),[result,setResult]=useState<api.Scan|null>(null);
  const [catalog,setCatalog]=useState<api.SymbolInfo[]>([]),[review,setReview]=useState<string[]>([]),[reviewOpen,setReviewOpen]=useState(false);
  const [garments,setGarments]=useState<api.Garment[]>([]),[selection,setSelection]=useState<string[]>([]),[checkedLoad,setCheckedLoad]=useState<api.Check|null>(null);
  const [name,setName]=useState(''),[color,setColor]=useState<'light'|'dark'|'unknown'>('unknown'),[notes,setNotes]=useState(''),[confirmed,setConfirmed]=useState(false);
  const [enhanced,setEnhanced]=useState(false),[status,setStatus]=useState('Checking model'),[busy,setBusy]=useState(''),[error,setError]=useState(''),[query,setQuery]=useState('');
  const [width,setWidth]=useState(0);
  const describe=(raw:string)=>catalog.find(x=>x.class_name===raw)||result?.detections.find(x=>x.class_name===raw)||{title:raw.replace(/_/g,' '),category:'Unmapped',instruction:'Check the original label.'};
  const fail=(e:unknown)=>setError(e instanceof Error?e.message:'Unable to connect to the MDA server.');
  async function load(){
    try{setGarments(await api.wardrobe());}catch(e){fail(e);}
  }
  async function health(){setStatus('Checking model');try{const h=await api.health();setStatus(h.status==='ready'?'RT-DETR · '+h.device:'Model unavailable');if(h.status!=='ready')setError(h.message||'Check the server.');}catch(e){setStatus('Server unavailable');fail(e);}}
  useEffect(()=>{void health();void api.symbols().then(setCatalog).catch(fail);void load();},[]);
  function navigate(next:Page){setPage(next);setError('');if(next==='wardrobe'||next==='planner')void load();}
  function setLabels(next:string[]){setReview(next);setConfirmed(false);}
  function reset(){setPhoto(null);setResult(null);setReviewOpen(false);setLabels([]);setName('');setNotes('');setColor('unknown');setError('');}
  async function pick(camera:boolean){
    if(busy)return;setBusy('Opening photo');setError('');
    try{const p=await choosePhoto(camera);if(p){reset();setPhoto(p);}}catch(e){fail(e);}finally{setBusy('');}
  }
  async function run(){
    if(!photo||busy)return;setBusy('Scanning label');setError('');setResult(null);setReviewOpen(false);setLabels([]);
    try{const out=await api.scan(photo,enhanced);setResult(out);setLabels([...new Set(out.detections.map(x=>x.class_name))]);setReviewOpen(true);}
    catch(e){fail(e);}finally{setBusy('');}
  }
  async function save(){
    if(!name.trim()||!confirmed||!review.length||busy)return;setBusy('Saving garment');setError('');
    try{await api.save({name:name.trim(),color,notes,symbols:review,confirmed:true});setConfirmed(false);navigate('wardrobe');}
    catch(e){fail(e);}finally{setBusy('');}
  }
  function deleteGarment(g:api.Garment){
    Alert.alert('Remove garment?',g.name,[{text:'Cancel',style:'cancel'},{text:'Remove',style:'destructive',onPress:()=>{void (async()=>{try{await api.remove(g.id);setSelection(x=>x.filter(id=>id!==g.id));setCheckedLoad(null);await load();}catch(e){fail(e);}})();}}]);
  }
  async function check(){
    if(selection.length<2||busy)return;setBusy('Checking load');setError('');
    try{setCheckedLoad(await api.checkLoad(selection));}catch(e){fail(e);}finally{setBusy('');}
  }
  const photoRatio=result?result.width/result.height:photo?photo.width/photo.height:1;
  const imgWidth=Math.min(Math.max(0,width),400*photoRatio),imgHeight=imgWidth/photoRatio;
  const nav:[Page,string,React.ComponentProps<typeof Ionicons>['name']][]=[['scanner','Scan','scan-outline'],['wardrobe','Wardrobe','shirt-outline'],['planner','Planner','water-outline'],['guide','Guide','book-outline']];
  const disabled=!!busy;
  return <SafeAreaView style={s.safe}><StatusBar barStyle="light-content"/>
    <View style={s.header}><View><Text style={s.brand}>MDA</Text><Text style={s.subtitle}>FABRICCARE</Text></View><Pressable onPress={()=>void health()}><Text style={s.status}>{status}</Text></Pressable></View>
    <ScrollView contentContainerStyle={s.content} keyboardShouldPersistTaps="handled">
      {error?<Text style={s.error}>{error}</Text>:null}
      {page==='scanner'&&<>
        <Text style={s.title}>Scan a care label</Text><Text style={s.body}>Photograph the complete care label and review the detected symbols.</Text>
        <Panel><View style={{alignItems:'center'}} onLayout={e=>setWidth(e.nativeEvent.layout.width)}>
          {photo&&imgWidth>0?<View style={{width:imgWidth,height:imgHeight,position:'relative',overflow:'hidden',borderRadius:10}}>
            <Image source={{uri:result?.image||photo.uri}} style={{width:imgWidth,height:imgHeight}} resizeMode="stretch"/>
            {result?.detections.map(d=><View key={d.id} pointerEvents="none" style={{position:'absolute',left:d.box[0]*imgWidth,top:d.box[1]*imgHeight,width:(d.box[2]-d.box[0])*imgWidth,height:(d.box[3]-d.box[1])*imgHeight,borderWidth:2,borderColor:d.confidence<.5?'#E5AC53':'#3BD29D'}}><Text style={s.boxLabel}>{d.id}</Text></View>)}
          </View>:<View style={s.empty}><Ionicons name="scan-outline" size={62} color={C.green}/><Text style={s.body}>Take a photo or choose one from your gallery.</Text></View>}
        </View><Button title="Take photo" onPress={()=>void pick(true)} disabled={disabled}/><Button title="Choose from gallery" onPress={()=>void pick(false)} secondary disabled={disabled}/>
        <View style={s.row}><Text style={s.body}>Enhance dark image (optional)</Text><Switch value={enhanced} onValueChange={setEnhanced} disabled={disabled}/></View>
        <Button title="Scan label" onPress={()=>void run()} disabled={!photo||disabled}/>
        <Button title="Review manually" secondary onPress={()=>setReviewOpen(true)} disabled={!photo||disabled}/>
        <Button title="New scan" secondary onPress={reset} disabled={disabled}/></Panel>
        {result&&<Panel><Text style={s.h2}>{result.detections.length} detected symbols</Text><Text style={s.body}>{result.device} · {(result.processing_ms/1000).toFixed(2)} s</Text>
          {!result.detections.length&&<Text style={s.body}>Try a clearer photo or add symbols manually.</Text>}
          {result.detections.map(d=><View key={d.id} style={s.item}><Text style={s.h3}>{d.id}. {d.title} · {Math.round(d.confidence*100)}%</Text><Text style={s.body}>{d.instruction}</Text></View>)}</Panel>}
        {reviewOpen&&<Panel><Text style={s.h2}>Review & save</Text><Text style={s.body}>Remove incorrect symbols, add missing ones, and verify the original label.</Text>
          {review.map(raw=><Pressable key={raw} onPress={()=>setLabels(review.filter(x=>x!==raw))} disabled={disabled} style={s.chip}><Text style={s.green}>{describe(raw).title}  ×</Text></Pressable>)}
          <TextInput placeholder="Search symbols to add" placeholderTextColor={C.muted} style={s.field} value={query} onChangeText={setQuery}/>
          {catalog.filter(x=>(x.title+' '+x.class_name).toLowerCase().includes(query.toLowerCase())&&!review.includes(x.class_name)).slice(0,query?12:4).map(x=><Pressable key={x.class_name} onPress={()=>setLabels([...review,x.class_name])} disabled={disabled} style={s.item}><Text style={s.green}>+ {x.title}</Text></Pressable>)}
          <TextInput style={s.field} placeholder="Garment name" placeholderTextColor={C.muted} maxLength={80} value={name} onChangeText={setName}/>
          <Text style={s.body}>Color group</Text><View style={s.row}>{(['unknown','light','dark'] as const).map(x=><Pressable key={x} onPress={()=>setColor(x)} style={[s.chip,color===x&&{backgroundColor:'#3B4A28'}]}><Text style={s.green}>{x==='unknown'?'Unknown':x==='light'?'Light':'Dark'}</Text></Pressable>)}</View>
          <TextInput style={s.field} placeholder="Notes (optional)" placeholderTextColor={C.muted} maxLength={500} value={notes} onChangeText={setNotes} multiline/>
          <View style={s.row}><Text style={[s.body,{flex:1}]}>I checked all symbols against the original label.</Text><Switch value={confirmed} onValueChange={setConfirmed} disabled={disabled}/></View>
          <Button title="Save to wardrobe" onPress={()=>void save()} disabled={!confirmed||!review.length||!name.trim()||disabled}/>
        </Panel>}
        <Text style={s.body}>AI predictions may be incorrect even at high confidence. Verify all printed care instructions.</Text>
      </>}
      {page==='wardrobe'&&<><Text style={s.title}>My wardrobe</Text><Button title="Scan a garment" onPress={()=>navigate('scanner')}/>{!garments.length&&<Panel><Text style={s.body}>No saved garments yet.</Text></Panel>}{garments.map(g=><Panel key={g.id}><Text style={s.h2}>{g.name}</Text><Text style={s.body}>Color: {g.color}</Text>{g.symbols.map(x=><Text key={x} style={s.green}>• {describe(x).title}</Text>)}{g.notes?<Text style={s.body}>{g.notes}</Text>:null}<Button secondary title="Remove garment" onPress={()=>deleteGarment(g)}/></Panel>)}</>}
      {page==='planner'&&<><Text style={s.title}>Wash planner</Text><Text style={s.body}>Select at least two garments. The check is limited to confirmed care symbols and color groups.</Text><Panel>{!garments.length&&<Text style={s.body}>Save garments first.</Text>}{garments.map(g=><Pressable key={g.id} disabled={disabled} style={s.item} onPress={()=>{setSelection(x=>x.includes(g.id)?x.filter(id=>id!==g.id):[...x,g.id]);setCheckedLoad(null);}}><Text style={s.h3}>{selection.includes(g.id)?'✓':'○'}  {g.name}</Text></Pressable>)}<Button title="Check compatibility" onPress={()=>void check()} disabled={selection.length<2||disabled}/></Panel>{checkedLoad&&<Panel><Text style={s.h2}>{checkedLoad.title}</Text>{checkedLoad.notes.map((n,i)=><Text key={i} style={s.body}>• {n}</Text>)}</Panel>}</>}
      {page==='guide'&&<><Text style={s.title}>Care guide</Text><Panel><Text style={s.h2}>More ways to care</Text><Text style={s.body}>Open the responsive web workspace for OCR, stain rescue, machine settings and detailed garment profiles.</Text><Button title="Open MDA workspace" onPress={()=>{void Linking.openURL(api.API_URL+"/").catch(fail);}}/></Panel><TextInput style={s.field} placeholder="Search symbols" placeholderTextColor={C.muted} value={query} onChangeText={setQuery}/>{catalog.filter(x=>(x.title+' '+x.category+' '+x.class_name).toLowerCase().includes(query.toLowerCase())).map(x=><Panel key={x.class_name}><Text style={s.body}>{x.category}</Text><Text style={s.h3}>{x.title}</Text><Text style={s.body}>{x.instruction}</Text></Panel>)}</>}
      {busy&&<View style={s.row}><ActivityIndicator color={C.green}/><Text style={s.body}>{busy}…</Text></View>}
    </ScrollView>
    <View style={s.tabs}>{nav.map(([p,label,icon])=><Pressable key={p} style={s.tab} onPress={()=>navigate(p)} disabled={disabled}><Ionicons name={icon} size={22} color={page===p?C.green:C.muted}/><Text style={{color:page===p?C.green:C.muted,fontSize:11,fontWeight:page===p?'700':'400'}}>{label}</Text></Pressable>)}</View>
  </SafeAreaView>;
}
export default function App(){return <SafeAreaProvider><Studio/></SafeAreaProvider>;}
const s=StyleSheet.create({
 safe:{flex:1,backgroundColor:C.bg},header:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',padding:16,backgroundColor:C.panel,borderBottomWidth:1,borderColor:C.line},brand:{fontSize:26,fontWeight:'900',color:C.green,letterSpacing:-1.5},subtitle:{fontSize:10,fontWeight:'700',letterSpacing:2,color:C.muted},status:{color:C.green,fontSize:11,fontWeight:'600',maxWidth:155,textAlign:'right'},content:{padding:16,gap:13,paddingBottom:25},title:{fontSize:30,fontWeight:'800',letterSpacing:-1.2,color:C.ink},h2:{fontSize:19,fontWeight:'700',color:C.ink},h3:{fontSize:15,fontWeight:'700',color:C.ink},body:{fontSize:14,lineHeight:20,color:C.muted},panel:{backgroundColor:C.panel,borderRadius:16,borderWidth:1,borderColor:C.line,padding:15,gap:10},button:{padding:13,borderRadius:10,backgroundColor:C.green,alignItems:'center'},buttonText:{fontSize:14,fontWeight:'700',color:'#172009'},secondary:{backgroundColor:C.panel,borderWidth:1,borderColor:C.line},empty:{minHeight:160,justifyContent:'center',alignItems:'center',gap:10},boxLabel:{alignSelf:'flex-start',backgroundColor:C.green,color:'#fff',fontSize:11,fontWeight:'700',paddingHorizontal:4},row:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',gap:8},item:{borderBottomWidth:1,borderColor:C.line,paddingVertical:10,gap:4},chip:{backgroundColor:C.tint,borderRadius:12,padding:9},green:{color:C.green,fontSize:14,fontWeight:'600'},field:{borderWidth:1,borderColor:C.line,padding:11,borderRadius:10,color:C.ink,fontSize:14,backgroundColor:'#101410'},error:{backgroundColor:'#392622',color:C.warn,padding:11,borderRadius:10},tabs:{flexDirection:'row',borderTopWidth:1,borderColor:C.line,backgroundColor:C.panel,paddingVertical:9},tab:{flex:1,alignItems:'center',gap:3}
});

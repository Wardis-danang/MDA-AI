import { File } from 'expo-file-system';
import { fetch } from 'expo/fetch';
import { Platform } from 'react-native';
export const API_URL=(process.env.EXPO_PUBLIC_API_URL || (Platform.OS==='android'?'http://10.0.2.2:8000':'http://127.0.0.1:8000')).replace(/\/$/,'');
export type Photo={uri:string;width:number;height:number};
export type SymbolInfo={class_name:string;title:string;category:string;instruction:string;known:boolean};
export type Detection=SymbolInfo&{id:number;class_id:number;confidence:number;box:number[]};
export type Scan={image:string;width:number;height:number;detections:Detection[];class_names:string[];device:string;processing_ms:number;enhanced:boolean};
export type GarmentInput={name:string;color:'light'|'dark'|'unknown';symbols:string[];confirmed:true;notes:string};
export type Garment=GarmentInput&{id:string;created_at:string};
export type Check={status:'conditional'|'review'|'separate';title:string;notes:string[]};
export type Health={status:string;model:string;device?:string;message?:string};
async function request<T>(path:string,init?:Parameters<typeof fetch>[1],timeout=120000):Promise<T>{
  const ctrl=new AbortController();const timer=setTimeout(()=>ctrl.abort(),timeout);
  try{
    const res=await fetch(API_URL+path,{...init,signal:ctrl.signal});
    const body=await res.json().catch(()=>null);
    if(!res.ok)throw new Error(typeof body?.detail==='string'?body.detail:'Server error ('+res.status+').');
    return body as T;
  }catch(error){if(ctrl.signal.aborted)throw new Error('Server timed out. Check that the MDA backend is running.');throw error;}
  finally{clearTimeout(timer);}
}
const json=(method:string,data:unknown)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
export const health=()=>request<Health>('/api/health');
export const symbols=()=>request<SymbolInfo[]>('/api/symbols');
export const wardrobe=()=>request<Garment[]>('/api/wardrobe');
export const save=(item:GarmentInput)=>request<Garment>('/api/wardrobe',json('POST',item));
export const remove=(id:string)=>request<{deleted:boolean}>('/api/wardrobe/'+encodeURIComponent(id),{method:'DELETE'});
export const checkLoad=(ids:string[])=>request<Check>('/api/compatibility',json('POST',{ids}));
export function scan(photo:Photo,enhanced:boolean,confidence=.25){
  const form=new FormData();form.append('file',new File(photo.uri));form.append('confidence',String(confidence));form.append('enhance_dark',String(enhanced));
  return request<Scan>('/api/scan',{method:'POST',body:form});
}

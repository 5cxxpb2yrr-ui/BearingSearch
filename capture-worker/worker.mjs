// Isolated capture Worker. It never fetches a supplied URL or uses the research gateway.
export const CAPTURE_BYTES=2_000_000, CAPTURE_TTL=86400000, CAPTURE_COUNT=10;
const BODY_BYTES=2_670_000, ID=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;
const METHODS=new Set(['/inbox/list','/inbox/read','/inbox/ack']);
function json(body,status=200,origin=null){return new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Vary':'Origin',...(origin?{'Access-Control-Allow-Origin':origin}:{})}});}
function validSecret(s){return typeof s==='string'&&/^[A-Za-z0-9_-]{43,128}$/.test(s);}
async function equal(a,b){const enc=new TextEncoder(),[x,y]=await Promise.all([a,b].map(v=>crypto.subtle.digest('SHA-256',enc.encode(v))));let diff=0;const A=new Uint8Array(x),B=new Uint8Array(y);for(let i=0;i<A.length;i++)diff|=A[i]^B[i];return diff===0;}
export function sourceURL(v){
 if(v==null||v==='')return '';
 if(typeof v!=='string'||v.length>1500)throw Error('Invalid URL');
 const u=new URL(v);
 if(u.protocol!=='https:'||u.username||u.password||u.port||!/^([a-z0-9-]+\.)+[a-z]{2,63}$/i.test(u.hostname)||/\.(?:localhost|local|internal|test|invalid)$/i.test(u.hostname))throw Error('Only public HTTPS source links are supported');
 return u.href;
}
function imageType(bytes){
 const sig=(...a)=>a.every((v,i)=>bytes[i]===v);
 if(sig(255,216,255))return 'image/jpeg';
 if(sig(137,80,78,71,13,10,26,10))return 'image/png';
 if(String.fromCharCode(...bytes.slice(0,4))==='RIFF'&&String.fromCharCode(...bytes.slice(8,12))==='WEBP')return 'image/webp';
 return '';
}
async function body(req,max){
 if(Number(req.headers.get('Content-Length'))>max)throw Error('Excessive request size');
 const reader=req.body?.getReader();if(!reader)throw Error('Missing body');
 let size=0;const decoder=new TextDecoder('utf-8',{fatal:true});let data='';
 while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>max){await reader.cancel();throw Error('Excessive request size');}data+=decoder.decode(value,{stream:true});}
 data+=decoder.decode();const obj=JSON.parse(data);if(!obj||typeof obj!=='object'||Array.isArray(obj))throw Error('Invalid JSON object');return obj;
}
export function validateCapture(data){
 if(Object.keys(data).some(k=>!['sourceUrl','imageBase64','mimeType'].includes(k)))throw Error('Unexpected capture fields');
 const sourceUrl=sourceURL(data.sourceUrl);
 if(data.imageBase64===undefined||data.imageBase64===''){if(!sourceUrl||data.mimeType)throw Error('Share one image or HTTPS source URL');return {sourceUrl,mimeType:'',imageBase64:'',size:0};}
 const base64=data.imageBase64;
 if(typeof base64!=='string'||base64.length>Math.ceil(CAPTURE_BYTES/3)*4||base64.length%4!==0||!/^[A-Za-z0-9+/]+={0,2}$/.test(base64))throw Error('Invalid or oversized image encoding');
 const raw=atob(base64);if(!raw.length||raw.length>CAPTURE_BYTES)throw Error('Image exceeds 2 MB');
 const type=imageType(Uint8Array.from(raw.slice(0,12),c=>c.charCodeAt(0)));if(!type||type!==data.mimeType)throw Error('Choose JPEG, PNG or WebP with a matching MIME type');
 return {sourceUrl,mimeType:type,imageBase64:base64,size:raw.length};
}
export default {async fetch(req,env){
 const origin=req.headers.get('Origin'),path=new URL(req.url).pathname,review=METHODS.has(path),submit=path==='/capture';
 if(!review&&!submit)return json({error:'Not found'},404);
 if(review&&origin!==env.ALLOWED_ORIGIN||submit&&origin)return json({error:'Origin denied'},403);
 const cors=review?origin:null;
 if(review&&req.method==='OPTIONS')return new Response(null,{status:204,headers:{'Access-Control-Allow-Origin':cors,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'Authorization, Content-Type','Cache-Control':'no-store','Vary':'Origin'}});
 if(req.method!=='POST')return json({error:'Method not allowed'},405,cors);
 if(!env.CAPTURE_INBOX||!validSecret(env.CAPTURE_WRITE_TOKEN)||!validSecret(env.CAPTURE_REVIEW_TOKEN)||env.CAPTURE_WRITE_TOKEN===env.CAPTURE_REVIEW_TOKEN)return json({error:'Private inbox not configured'},503,cors);
 const auth=req.headers.get('Authorization')||'';
 if(!auth.startsWith('Bearer ')||!validSecret(auth.slice(7))||!await equal(auth.slice(7),submit?env.CAPTURE_WRITE_TOKEN:env.CAPTURE_REVIEW_TOKEN))return json({error:'Unauthorized'},401,cors);
 try{if(!env.CAPTURE_LIMITER||(await env.CAPTURE_LIMITER.limit({key:submit?'submit':'review'})).success!==true)return json({error:'Rate limit'},429,cors);}catch{return json({error:'Rate limiter unavailable'},503,cors);}
 if(!/^application\/json(?:;|$)/i.test(req.headers.get('Content-Type')||''))return json({error:'Expected JSON'},415,cors);
 let parsed;
 try{parsed=await body(req,submit?BODY_BYTES:1024);if(submit)parsed=validateCapture(parsed);else if(path==='/inbox/list'){if(Object.keys(parsed).length)throw Error('Unexpected fields');}else if(Object.keys(parsed).length!==1||!ID.test(parsed.id||''))throw Error('Invalid capture ID');}
 catch(e){return json({error:String(e.message).slice(0,120)},400,cors);}
 try{
  const inbox=env.CAPTURE_INBOX.getByName('private-owner');
  if(submit){const result=await inbox.create(parsed);return result?json({accepted:true,id:result.id,expiresAt:result.expiresAt},201):json({error:'Inbox full. Review existing captures.'},409);}
  if(path==='/inbox/list')return json({items:await inbox.list()},200,cors);
  if(path==='/inbox/read'){const record=await inbox.read(parsed.id);return record?json({item:record},200,cors):json({error:'Capture expired or removed'},404,cors);}
  await inbox.ack(parsed.id);return json({removed:true},200,cors);
 }catch{return json({error:'Private inbox unavailable'},503,cors);}
}};

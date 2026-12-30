import { accessIdentity } from './access.mjs';
import { portal } from './portal.mjs';
const DOMAIN=/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
const LIMIT=4096;
const IMAGE_CATEGORIES=new Set(['industrial bearing','electric motor','industrial sensor','industrial motor drive','industrial gearbox','industrial seal','industrial O-rings','radial shaft oil seal','industrial pump','industrial valve','solenoid coil','pneumatic component','pneumatic cylinder','pneumatic fitting']);
function json(data,status,origin){return new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json','Cache-Control':'no-store','Vary':'Origin',...(origin?{'Access-Control-Allow-Origin':origin}:{})}});}
async function sameSecret(a,b){const enc=new TextEncoder(),[x,y]=await Promise.all([a,b].map(v=>crypto.subtle.digest('SHA-256',enc.encode(v))));const A=new Uint8Array(x),B=new Uint8Array(y);let diff=0;for(let i=0;i<A.length;i++)diff|=A[i]^B[i];return diff===0;}
async function authorize(auth,env){
 if(auth.length>1024||!auth.startsWith('Bearer '))return null;
 let entries;try{entries=Object.entries(JSON.parse(env.DISCOVERY_TECHNICIAN_CODES||'{}'));}catch{return null;}
 if(!entries.length||entries.length>50||entries.some(([id,code])=>!/^[-a-zA-Z0-9_]{1,40}$/.test(id)||typeof code!=='string'||code.length<32||code.length>256)||new Set(entries.map(([,code])=>code)).size!==entries.length)return null;
 const matches=await Promise.all(entries.map(async ([id,code])=>await sameSecret(auth.slice(7),code)?id:null));
 return matches.find(Boolean)||null;
}
async function readBody(req){if(Number(req.headers.get('Content-Length'))>LIMIT)throw Error('body too large');const reader=req.body?.getReader();if(!reader)throw Error('missing body');const decoder=new TextDecoder();let total=0,s='';while(true){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>LIMIT){await reader.cancel();throw Error('body too large');}s+=decoder.decode(value,{stream:true});}return JSON.parse(s+decoder.decode());}
function safeResult(r){try{const u=new URL(r.url);if(u.protocol!=='https:'||u.username||u.password||u.href.length>2000)return null;return {title:String(r.title||u.hostname).slice(0,220),url:u.href,content:String(r.content||'').slice(0,200)};}catch{return null;}}
function imageIdentity(body){
 const x=body?.imageIdentity;if(!x||typeof x!=='object'||Array.isArray(x)||Object.keys(x).some(k=>!['manufacturer','designation','category'].includes(k)))return null;
 const clean=(v,n)=>typeof v==='string'&&v.trim()&&v.length<=n&&!/[\x00-\x1f]/.test(v)?v.trim():'';
 const manufacturer=clean(x.manufacturer,100),designation=clean(x.designation,120),category=x.category;
 return manufacturer&&designation&&IMAGE_CATEGORIES.has(category)?{manufacturer,designation,category}:null;
}
function exactText(text,term){const a=String(text).normalize('NFKC').toUpperCase(),b=term.normalize('NFKC').toUpperCase();const at=a.indexOf(b);return at>=0&&!/[A-Z0-9_-]/.test(a[at-1]||'')&&!/[A-Z0-9_-]/.test(a[at+b.length]||'');}
// Treat punctuation inside a designation as identity, not interchangeable formatting.
// A terminal sentence period is ordinary punctuation, but a period followed by a
// letter/digit can extend a designation (e.g. decimal bore).
function exactDesignationText(text,identity){
 const a=String(text).normalize('NFKC').toUpperCase(),part=identity.designation.normalize('NFKC').toUpperCase();
 const maker=identity.manufacturer.normalize('NFKC').trim().toUpperCase();
 const bearing=identity.category==='industrial bearing'&&['NTN','SKF','FAG','SCHAEFFLER','NSK','KOYO','TIMKEN','SNR','NTN-SNR'].includes(maker);
 let pos=-1,found=false;
 while((pos=a.indexOf(part,pos+1))>=0){
  const end=pos+part.length,before=a[pos-1]||'',after=a[end]||'';
  if(/[A-Z0-9_+/-]/.test(before)||/[A-Z0-9_+/-]/.test(after)||
     (before==='.'&&/[A-Z0-9]/.test(a[pos-2]||''))||(after==='.'&&/[A-Z0-9]/.test(a[end+1]||'')))continue;
  // Known bearing suffix tokens may also be separated by a space. Do not
  // silently accept a base designation when that token adds a variant.
  if(bearing&&/^\s+(?:C[1-5]|CM|EM|GJN|2RS(?:H|1)?|LLU|LLB|ZZ|Z)(?=$|[\s.,;:!)\]/-])/i.test(a.slice(end)))continue;
  found=true;break;
 }
 if(!found)return false;
 if(bearing){
  // Reject image/title text listing a second plausible bearing model. Do not
  // apply bearing-specific model/suffix heuristics to other component families.
  const model=part.match(/^[A-Z]{0,4}\d{3,6}/)?.[0];
  if(model){
   const terms=a.match(/[A-Z0-9][A-Z0-9_+./-]*/g)||[];
   for(let token of terms){
    // Only remove a sentence-ending period, never internal punctuation.
    token=token.replace(/\.$/,'');
    if(token===part)continue;
    if(token.startsWith(model)||/^[A-Z]{0,4}\d{4,6}(?:[A-Z][A-Z0-9_+./-]*)?$/.test(token))return false;
   }
  }
 }
 return true;
}
function safeImageResult(r,identity){
 const result=safeResult(r);if(!result)return null;
 // Per-result metadata only, not query-level image suggestions. Exact title tokens
 // are evidence of a candidate, not proof the depicted variant is correct.
 if(!identity||!exactText(result.title,identity.manufacturer)||!exactDesignationText(result.title,identity))return result;
 const images=[];for(const entry of Array.isArray(r.images)?r.images.slice(0,6):[]){
  const raw=entry?.url,description=entry?.description;
  if(typeof raw!=='string'||raw.length>1500||typeof description!=='string'||description.length>500||!exactDesignationText(description,identity)||/logo|placeholder|fallback|no[-_ ]?image/i.test(description))continue;
  try{const u=new URL(raw);if(u.protocol!=='https:'||u.username||u.password||u.port||!DOMAIN.test(u.hostname)||/\.(?:local|internal|test|invalid)$/.test(u.hostname)||/logo|placeholder|fallback|no[-_ ]?image/i.test(u.pathname))continue;images.push({url:u.href,sourceUrl:result.url,label:'Source-linked image candidate · verify exact model'});}catch{}
  if(images.length===2)break;
 }
 return images.length?{...result,imageCandidates:images}:result;
}
export default {async fetch(req,env,ctx){
 const origin=req.headers.get('Origin'),allowed=env.ALLOWED_ORIGIN,u=new URL(req.url);
 const emailRoute=u.pathname==='/email'||u.pathname==='/email/'||u.pathname==='/email/search';
 let technician,corsOrigin;
 if(emailRoute){
  if(!env.ACCESS_ISSUER||!env.ACCESS_AUDIENCE||env.ACCESS_PORTAL_ORIGIN!==u.origin||!/^https:\/\/[a-z0-9.-]+$/.test(allowed||''))return json({error:'Email sign-in not configured'},503);
  if(u.pathname!=='/email/search'&&req.method!=='GET')return json({error:'Method not allowed'},405);
  if(u.pathname==='/email/search'&&(req.method!=='POST'||origin!==u.origin))return json({error:'Origin or method denied'},403);
  let diagnostic='token_invalid';const identity=await accessIdentity(req,env,reason=>{diagnostic=reason;},ctx);if(!identity)return json({error:'Unauthorized',...(env.ACCESS_DIAGNOSTICS==='true'?{diagnostic}:{})},401);
  if(u.pathname!=='/email/search')return portal(allowed);
  technician='email:'+identity;
 }else{
  if(!origin||origin!==allowed)return json({error:'Origin denied'},403);
  if(u.pathname!=='/search')return json({error:'Not found'},404,origin);
  if(req.method==='OPTIONS')return new Response(null,{status:204,headers:{'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'Content-Type, Authorization','Access-Control-Max-Age':'600','Vary':'Origin','Cache-Control':'no-store'}});
  if(req.method!=='POST')return json({error:'Method not allowed'},405,origin);
  if(!env.DISCOVERY_TECHNICIAN_CODES)return json({error:'Gateway not configured'},503,origin);
  technician=await authorize(req.headers.get('Authorization')||'',env);if(!technician)return json({error:'Unauthorized'},401,origin);
  corsOrigin=origin;
 }
 if(!env.TAVILY_API_KEY||!env.SEARCH_LIMITER||!env.MONTHLY_QUOTA)return json({error:'Gateway not configured'},503,corsOrigin);
 try{const limit=await env.SEARCH_LIMITER.limit({key:'tech:'+technician});if(!limit.success)return json({error:'Rate limit'},429,corsOrigin);}catch{return json({error:'Rate limiter unavailable'},503,corsOrigin);}
 if(!/^application\/json(?:;|$)/i.test(req.headers.get('Content-Type')||''))return json({error:'Expected JSON'},415,corsOrigin);
 let body;try{body=await readBody(req);}catch{return json({error:'Invalid JSON or excessive request size'},400,corsOrigin);}
 let query=typeof body?.query==='string'?body.query.trim():'';const domain=typeof body?.domain==='string'?body.domain.trim().toLowerCase():'';
 const wantsImages=body?.imageIdentity!==undefined,identity=wantsImages?imageIdentity(body):null;
 if(wantsImages&&(!identity||env.ALLOW_IMAGE_CANDIDATES!=='true'))return json({error:'Image candidate discovery unavailable'},400,corsOrigin);
 if(identity)query=[identity.manufacturer,identity.designation,identity.category].join(' ');
 if(!query||query.length>300||domain.length>150||(domain&&!DOMAIN.test(domain)))return json({error:'Invalid query or domain'},400,corsOrigin);
 // Refuse malformed provider credentials before reserving a credit.
 const apiKey=env.TAVILY_API_KEY.trim();
 if(!/^tvly-[^\s"']+$/.test(apiKey))return json({error:'Gateway not configured'},503,corsOrigin);
 // Reserve one basic-search credit before contacting Tavily. Failed requests remain
 // reserved because a provider-side charge may already have occurred.
 try{const month=new Date().toISOString().slice(0,7);const cap=Number(env.MONTHLY_CREDIT_LIMIT);
 if(!Number.isInteger(cap)||cap<1||cap>1000)return json({error:'Quota not configured'},503,corsOrigin);
 const reserved=await env.MONTHLY_QUOTA.getByName(month).reserve(cap);
 if(!reserved)return json({error:'Monthly research allowance reached'},429,corsOrigin);
 }catch{return json({error:'Quota unavailable'},503,corsOrigin);}
 // Use an explicit Worker request-context timer and never forward credentials
 // through a redirect. Keep the public error response free of provider detail.
 let timer;
 try{
 const controller=new AbortController();timer=setTimeout(()=>controller.abort(),25000);
 const resp=await fetch('https://api.tavily.com/search',{method:'POST',headers:{'Authorization':'Bearer '+apiKey,'Content-Type':'application/json'},body:JSON.stringify({query,search_depth:'basic',max_results:8,include_answer:false,include_raw_content:false,include_images:!!identity,...(identity?{include_image_descriptions:true}:{}),auto_parameters:false,...(domain?{include_domains:[domain]}:{})}),signal:controller.signal,redirect:'manual'});
 if(!resp.ok)return json({error:'Search provider unavailable'},resp.status===429?429:502,corsOrigin);
 const raw=await resp.json();if(!Array.isArray(raw.results))return json({error:'Invalid provider response'},502,corsOrigin);
 return json({results:raw.results.slice(0,8).map(r=>identity?safeImageResult(r,identity):safeResult(r)).filter(Boolean)},200,corsOrigin);
 }catch{return json({error:'Search provider unavailable'},502,corsOrigin);}
 finally{if(timer!==undefined)clearTimeout(timer);}
}};

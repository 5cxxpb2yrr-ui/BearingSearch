const DOMAIN=/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
const LIMIT=4096;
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
export default {async fetch(req,env){
 const origin=req.headers.get('Origin'),allowed=env.ALLOWED_ORIGIN;
 if(!origin||origin!==allowed)return json({error:'Origin denied'},403);
 if(new URL(req.url).pathname!=='/search')return json({error:'Not found'},404,origin);
 if(req.method==='OPTIONS')return new Response(null,{status:204,headers:{'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'Content-Type, Authorization','Access-Control-Max-Age':'600','Vary':'Origin','Cache-Control':'no-store'}});
 if(req.method!=='POST')return json({error:'Method not allowed'},405,origin);
 if(!env.DISCOVERY_TECHNICIAN_CODES||!env.TAVILY_API_KEY||!env.SEARCH_LIMITER||!env.MONTHLY_QUOTA)return json({error:'Gateway not configured'},503,origin);
 const auth=req.headers.get('Authorization')||'';
 const technician=await authorize(auth,env);if(!technician)return json({error:'Unauthorized'},401,origin);
 try{const limit=await env.SEARCH_LIMITER.limit({key:'tech:'+technician});if(!limit.success)return json({error:'Rate limit'},429,origin);}catch{return json({error:'Rate limiter unavailable'},503,origin);}
 if(!/^application\/json(?:;|$)/i.test(req.headers.get('Content-Type')||''))return json({error:'Expected JSON'},415,origin);
 let body;try{body=await readBody(req);}catch{return json({error:'Invalid JSON or excessive request size'},400,origin);}
 const query=typeof body?.query==='string'?body.query.trim():'',domain=typeof body?.domain==='string'?body.domain.trim().toLowerCase():'';
 if(!query||query.length>300||domain.length>150||(domain&&!DOMAIN.test(domain)))return json({error:'Invalid query or domain'},400,origin);
 // Refuse malformed provider credentials before reserving a credit.
 const apiKey=env.TAVILY_API_KEY.trim();
 if(!/^tvly-[^\s"']+$/.test(apiKey))return json({error:'Gateway not configured'},503,origin);
 // Reserve one basic-search credit before contacting Tavily. Failed requests remain
 // reserved because a provider-side charge may already have occurred.
 try{const month=new Date().toISOString().slice(0,7);const cap=Number(env.MONTHLY_CREDIT_LIMIT);
 if(!Number.isInteger(cap)||cap<1||cap>1000)return json({error:'Quota not configured'},503,origin);
 const reserved=await env.MONTHLY_QUOTA.getByName(month).reserve(cap);
 if(!reserved)return json({error:'Monthly research allowance reached'},429,origin);
 }catch{return json({error:'Quota unavailable'},503,origin);}
 // Use an explicit Worker request-context timer and never forward credentials
 // through a redirect. Keep the public error response free of provider detail.
 let timer;
 try{
 const controller=new AbortController();timer=setTimeout(()=>controller.abort(),25000);
 const resp=await fetch('https://api.tavily.com/search',{method:'POST',headers:{'Authorization':'Bearer '+apiKey,'Content-Type':'application/json'},body:JSON.stringify({query,search_depth:'basic',max_results:8,include_answer:false,include_raw_content:false,include_images:false,auto_parameters:false,...(domain?{include_domains:[domain]}:{})}),signal:controller.signal,redirect:'manual'});
 if(!resp.ok)return json({error:'Search provider unavailable'},resp.status===429?429:502,origin);
 const raw=await resp.json();if(!Array.isArray(raw.results))return json({error:'Invalid provider response'},502,origin);
 return json({results:raw.results.slice(0,8).map(safeResult).filter(Boolean)},200,origin);
 }catch{return json({error:'Search provider unavailable'},502,origin);}
 finally{if(timer!==undefined)clearTimeout(timer);}
}};

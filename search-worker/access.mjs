// Cloudflare Access JWT verification; no third-party runtime or browser credential storage.
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')), c=>c.charCodeAt(0));
const parse=s=>JSON.parse(new TextDecoder().decode(decode(s)));
function cookieToken(req){
 const cookies=(req.headers.get('Cookie')||'').split(';').map(s=>s.trim()).filter(s=>s.startsWith('CF_Authorization='));
 // Avoid interpreting ambiguous duplicated authorization cookies.
 return cookies.length===1?cookies[0].slice('CF_Authorization='.length):'';
}
async function emailKey(email){
 const normalized=email.trim().toLowerCase();
 if(!/^[^\s@]+@[^\s@]+$/.test(normalized)||normalized.length>320)return null;
 const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(normalized));
 return Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
}
export async function accessIdentity(req,env,onFailure=()=>{},ctx){
 const fail=reason=>{onFailure(reason);return null;};
 const issuer=env.ACCESS_ISSUER,aud=env.ACCESS_AUDIENCE;
 if(!/^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(issuer||'')||typeof aud!=='string'||!aud)return fail('configuration');
 // Prefer Cloudflare's platform-provided Access context when available. It is
 // request runtime metadata, not a caller-controlled HTTP header. Match the
 // dedicated application audience before accessing the authenticated identity.
 let runtimeAccess='unavailable';
 try{
  const access=ctx?.access;
  if(access){
   if(access.aud!==aud)return fail('runtime_access_audience');
   if(typeof access.getIdentity==='function'){
    const identity=await access.getIdentity();
    const key=typeof identity?.email==='string'?await emailKey(identity.email):null;
    if(key)return key;
    runtimeAccess='identity_missing';
   }
  }
 }catch{runtimeAccess='identity_unavailable';}
 // Access recommends the assertion header. Its documented browser cookie is
 // also an application JWT; verify it identically when the header is absent.
 const token=req.headers.get('Cf-Access-Jwt-Assertion')||cookieToken(req);
 if(!token)return fail('token_missing');
 if(token.length>8192||!/^[-\w]+\.[-\w]+\.[-\w]+$/.test(token))return fail('token_format');
 let stage='token_decode',timer;
 try{
  const [h,p,s]=token.split('.'),header=parse(h),claims=parse(p),now=Math.floor(Date.now()/1000);
  if(header.alg!=='RS256'||typeof header.kid!=='string')return fail('token_algorithm');
  if(claims.iss!==issuer)return fail('token_issuer');
  if(!Array.isArray(claims.aud)||!claims.aud.includes(aud))return fail('token_audience');
  if(!Number.isFinite(claims.exp)||claims.exp<=now||!Number.isFinite(claims.iat)||claims.iat>now+60||(claims.nbf!==undefined&&(!Number.isFinite(claims.nbf)||claims.nbf>now)))return fail('token_time');
  if(claims.type!=='app'||typeof claims.email!=='string'||!claims.email||typeof claims.sub!=='string'||!/^[a-zA-Z0-9_-]{1,128}$/.test(claims.sub))return fail('token_identity');
  stage='signing_keys_transport_'+runtimeAccess;
  const controller=new AbortController();timer=setTimeout(()=>controller.abort(),8000);
  const reply=await fetch(issuer+'/cdn-cgi/access/certs',{redirect:'manual',headers:{Accept:'application/json'},signal:controller.signal});
  if(!reply.ok)return fail('signing_keys_http_'+reply.status);
  stage='signing_keys_parse';
  const jwk=(await reply.json()).keys?.find(k=>k.kid===header.kid&&k.kty==='RSA');
  if(!jwk)return fail('signing_key_not_found');
  stage='signing_key_import';
  const key=await crypto.subtle.importKey('jwk',jwk,{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['verify']);
  stage='signature_invalid';
  return await crypto.subtle.verify('RSASSA-PKCS1-v1_5',key,decode(s),new TextEncoder().encode(h+'.'+p))?await emailKey(claims.email):fail(stage);
 }catch{return fail(stage);}
 finally{if(timer!==undefined)clearTimeout(timer);}
}

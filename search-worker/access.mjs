// Cloudflare Access JWT verification; no third-party runtime or browser credential storage.
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')), c=>c.charCodeAt(0));
const parse=s=>JSON.parse(new TextDecoder().decode(decode(s)));
function cookieToken(req){
 const cookies=(req.headers.get('Cookie')||'').split(';').map(s=>s.trim()).filter(s=>s.startsWith('CF_Authorization='));
 // Avoid interpreting ambiguous duplicated authorization cookies.
 return cookies.length===1?cookies[0].slice('CF_Authorization='.length):'';
}
export async function accessIdentity(req,env,onFailure=()=>{}){
 const fail=reason=>{onFailure(reason);return null;};
 const issuer=env.ACCESS_ISSUER,aud=env.ACCESS_AUDIENCE;
 if(!/^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(issuer||'')||typeof aud!=='string'||!aud)return fail('configuration');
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
  stage='signing_keys_unavailable';
  const controller=new AbortController();timer=setTimeout(()=>controller.abort(),8000);
  const reply=await fetch(issuer+'/cdn-cgi/access/certs',{redirect:'error',signal:controller.signal});
  if(!reply.ok)return fail('signing_keys_http_'+reply.status);
  const jwk=(await reply.json()).keys?.find(k=>k.kid===header.kid&&k.kty==='RSA');
  if(!jwk)return fail('signing_key_not_found');
  stage='signing_key_import';
  const key=await crypto.subtle.importKey('jwk',jwk,{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['verify']);
  stage='signature_invalid';
  return await crypto.subtle.verify('RSASSA-PKCS1-v1_5',key,decode(s),new TextEncoder().encode(h+'.'+p))?claims.sub:fail(stage);
 }catch{return fail(stage);}
 finally{if(timer!==undefined)clearTimeout(timer);}
}

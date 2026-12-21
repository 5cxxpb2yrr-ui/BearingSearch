// Cloudflare Access JWT verification; no third-party runtime or browser credential storage.
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')), c=>c.charCodeAt(0));
const parse=s=>JSON.parse(new TextDecoder().decode(decode(s)));
export async function accessIdentity(req,env){
 const issuer=env.ACCESS_ISSUER,aud=env.ACCESS_AUDIENCE;
 if(!/^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(issuer||'')||typeof aud!=='string'||!aud)return null;
 const token=req.headers.get('Cf-Access-Jwt-Assertion')||'';
 if(token.length>8192||!/^[-\w]+\.[-\w]+\.[-\w]+$/.test(token))return null;
 try{
  const [h,p,s]=token.split('.'),header=parse(h),claims=parse(p),now=Math.floor(Date.now()/1000);
  if(header.alg!=='RS256'||typeof header.kid!=='string'||claims.iss!==issuer||!Array.isArray(claims.aud)||!claims.aud.includes(aud)||claims.type!=='app'||!Number.isFinite(claims.exp)||claims.exp<=now||!Number.isFinite(claims.iat)||claims.iat>now+60||(claims.nbf!==undefined&&(!Number.isFinite(claims.nbf)||claims.nbf>now))||typeof claims.email!=='string'||!claims.email||typeof claims.sub!=='string'||!/^[a-zA-Z0-9_-]{1,128}$/.test(claims.sub))return null;
  const reply=await fetch(issuer+'/cdn-cgi/access/certs',{redirect:'error',signal:AbortSignal.timeout(5000)});
  if(!reply.ok)return null;
  const jwk=(await reply.json()).keys?.find(k=>k.kid===header.kid&&k.kty==='RSA');
  if(!jwk)return null;
  const key=await crypto.subtle.importKey('jwk',jwk,{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['verify']);
  return await crypto.subtle.verify('RSASSA-PKCS1-v1_5',key,decode(s),new TextEncoder().encode(h+'.'+p))?claims.sub:null;
 }catch{return null;}
}

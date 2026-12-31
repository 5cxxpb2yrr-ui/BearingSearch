import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';
const origin='https://5cxxpb2yrr-ui.github.io';
const owner='owner-fixture-012345678901234567890123456789', tech='tech-fixture-012345678901234567890123456789';
const env={ALLOWED_ORIGIN:origin,DISCOVERY_TECHNICIAN_CODES:JSON.stringify({owner,tech}),MONTHLY_CREDIT_LIMIT:'900',MONTHLY_QUOTA:{getByName:()=>({reserve:async()=>true})},TAVILY_API_KEY:'tvly-provider-fixture',SEARCH_LIMITER:{limit:async()=>({success:true})}};
const request=(body={query:'Example 123',domain:'example.com'},headers={},method='POST')=>new Request('https://gateway.example/search',{method,headers:{Origin:origin,Authorization:'Bearer '+owner,'Content-Type':'application/json',...headers},...(method==='POST'?{body:JSON.stringify(body)}:{})});
test('gateway CORS, auth, limits, provider data minimization and errors',async()=>{
 assert.equal((await worker.fetch(request({}, {Origin:'https://other.example'}),env)).status,403);
 assert.equal((await worker.fetch(request({}, {},'OPTIONS'),env)).status,204);
 assert.equal((await worker.fetch(request({}, {Authorization:'Bearer wrong'}),env)).status,401);
 assert.equal((await worker.fetch(request({query:'x',domain:'https://example.com'}),env)).status,400);
 assert.equal((await worker.fetch(request({query:'x'.repeat(301)}),env)).status,400);
 assert.equal((await worker.fetch(request({query:'x'.repeat(5000)}),env)).status,400);
 assert.equal((await worker.fetch(request(),{...env,SEARCH_LIMITER:{limit:async()=>({success:false})}})).status,429);
 const original=globalThis.fetch;let calls=0;
 try{
 globalThis.fetch=async (u,opts)=>{calls++;assert.equal(u,'https://api.tavily.com/search');assert.equal(opts.headers.Authorization,'Bearer tvly-provider-fixture');const b=JSON.parse(opts.body);assert.deepEqual(b.include_domains,['example.com']);assert.equal(b.query,'Example 123');assert.equal(b.include_raw_content,false);return Response.json({results:[{title:'Fixture',url:'https://example.com/item',content:'a'.repeat(600)},{title:'Unsafe',url:'javascript:alert(1)',content:'x'}]});};
 const response=await worker.fetch(request(),env);assert.equal(response.status,200);assert.equal(response.headers.get('Cache-Control'),'no-store');assert.equal(response.headers.get('Access-Control-Allow-Origin'),origin);
 assert.deepEqual(await response.json(),{results:[{title:'Fixture',url:'https://example.com/item',content:'a'.repeat(200)}]});assert.equal(calls,1);
 globalThis.fetch=async()=>new Response('',{status:503});assert.equal((await worker.fetch(request(),env)).status,502);
 }finally{globalThis.fetch=original;}
});

test('technician isolation, fail closed and global quota',async()=>{
 const original=globalThis.fetch;let calls=0;const keys=[];
 const common={...env,SEARCH_LIMITER:{limit:async({key})=>{keys.push(key);return {success:true};}}};
 try{
 globalThis.fetch=async()=>{calls++;return Response.json({results:[]});};
 assert.equal((await worker.fetch(request(),common)).status,200);
 assert.equal((await worker.fetch(request(undefined,{Authorization:'Bearer '+tech}),common)).status,200);
 assert.deepEqual(keys,['tech:owner','tech:tech']);
 assert.equal((await worker.fetch(request(undefined,{Authorization:'Bearer '+tech}),{...common,DISCOVERY_TECHNICIAN_CODES:JSON.stringify({owner})})).status,401);
 assert.equal((await worker.fetch(request(),{...common,MONTHLY_QUOTA:{getByName:()=>({reserve:async()=>false})}})).status,429);
 assert.equal((await worker.fetch(request(),{...common,MONTHLY_QUOTA:undefined})).status,503);
 assert.equal((await worker.fetch(request(),{...common,MONTHLY_CREDIT_LIMIT:'1001'})).status,503);
 assert.equal((await worker.fetch(request(),{...common,DISCOVERY_TECHNICIAN_CODES:JSON.stringify({owner,tech:owner})})).status,401);
 assert.equal(calls,2);
 }finally{globalThis.fetch=original;}
});
test('SQLite quota persists and refuses excess reservations',async()=>{
 const {DatabaseSync}=await import('node:sqlite');
 const {initQuota,reserveCredit}=await import('./quota.mjs');
 const db=new DatabaseSync(':memory:');
 const sql={exec:(q,...args)=>{const stmt=db.prepare(q);if(q.includes('RETURNING'))return {toArray:()=>stmt.all(...args)};stmt.run(...args);}};
 initQuota(sql);
 assert.equal(reserveCredit(sql,2),true);initQuota(sql);
 assert.equal(reserveCredit(sql,2),true);
 assert.equal(reserveCredit(sql,2),false);
 assert.equal(reserveCredit(sql,0),false);
 db.close();
});

 test('live-compatible request transport refuses redirects and malformed credentials',async()=>{
 const original=globalThis.fetch;let calls=0,reservations=0;
 const metered={...env,TAVILY_API_KEY:'  tvly-provider-fixture  ',MONTHLY_QUOTA:{getByName:()=>({reserve:async()=>{reservations++;return true;}})}};
 try{
 globalThis.fetch=async (url,opts)=>{calls++;assert.equal(opts.redirect,'manual');assert.ok(opts.signal instanceof AbortSignal);assert.equal(opts.headers.Authorization,'Bearer tvly-provider-fixture');return new Response('',{status:302,headers:{Location:'https://untrusted.example'}});};
 assert.equal((await worker.fetch(request(),metered)).status,502);
 assert.equal((await worker.fetch(request(),{...metered,TAVILY_API_KEY:'not-a-key'})).status,503);
 assert.equal(calls,1);assert.equal(reservations,1);
 globalThis.fetch=async()=>new Response('not JSON',{status:200});assert.equal((await worker.fetch(request(),metered)).status,502);
 }finally{globalThis.fetch=original;}
 });

test('email portal requires signed, scoped Access JWT and same-origin requests',async()=>{
 const issuer='https://example.cloudflareaccess.com',aud='fixture-audience',portalOrigin='https://gateway.example',secret=await crypto.subtle.generateKey({name:'RSASSA-PKCS1-v1_5',modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['sign','verify']);
 const jwk={...await crypto.subtle.exportKey('jwk',secret.publicKey),kid:'fixture'};
 const b64=v=>Buffer.from(v).toString('base64url'),now=Math.floor(Date.now()/1000);
 const jwt=async overrides=>{const h=b64(JSON.stringify({alg:'RS256',kid:'fixture'})),p=b64(JSON.stringify({iss:issuer,aud:[aud],type:'app',exp:now+600,iat:now,email:'owner@example.com',sub:'fixture-owner',...overrides}));return h+'.'+p+'.'+b64(await crypto.subtle.sign('RSASSA-PKCS1-v1_5',secret.privateKey,new TextEncoder().encode(h+'.'+p)));};
 const valid=await jwt({}),wrong=await jwt({aud:['other']}),expired=await jwt({exp:now-1});
 const cfg={...env,DISCOVERY_TECHNICIAN_CODES:undefined,ACCESS_ISSUER:issuer,ACCESS_AUDIENCE:aud,ACCESS_PORTAL_ORIGIN:portalOrigin};
 let calls=0;const keys=[],original=globalThis.fetch;
 const req=(path,token,method='GET',origin=portalOrigin)=>new Request(portalOrigin+path,{method,headers:{'Cf-Access-Jwt-Assertion':token,Origin:origin,'Content-Type':'application/json'},...(method==='POST'?{body:JSON.stringify({query:'fixture'})}:{})});
 try{
 globalThis.fetch=async u=>{if(u===issuer+'/cdn-cgi/access/certs')return Response.json({keys:[jwk]});calls++;return Response.json({results:[]});};
 assert.equal((await worker.fetch(req('/email/',''),cfg)).status,401);
 assert.equal((await worker.fetch(req('/email/',wrong),cfg)).status,401);
 assert.equal((await worker.fetch(req('/email/',expired),cfg)).status,401);
 assert.equal((await worker.fetch(req('/email/',valid.slice(0,-8)+'xxxxxxxx'),cfg)).status,401);
 assert.equal((await worker.fetch(req('/email/',valid),cfg)).status,200);
 const cookieRequest=new Request(portalOrigin+'/email/',{headers:{Cookie:'CF_Authorization='+valid}});
 assert.equal((await worker.fetch(cookieRequest,cfg)).status,200);
 const badCookie=new Request(portalOrigin+'/email/',{headers:{Cookie:'CF_Authorization='+wrong}});
 const bad=await worker.fetch(badCookie,{...cfg,ACCESS_DIAGNOSTICS:'true'});assert.equal(bad.status,401);assert.equal((await bad.json()).diagnostic,'token_audience');
 const duplicateCookie=new Request(portalOrigin+'/email/',{headers:{Cookie:'CF_Authorization='+valid+'; CF_Authorization='+valid}});
 assert.equal((await worker.fetch(duplicateCookie,cfg)).status,401);
 const headerWins=new Request(portalOrigin+'/email/',{headers:{Cookie:'CF_Authorization='+valid,'Cf-Access-Jwt-Assertion':wrong}});
 assert.equal((await worker.fetch(headerWins,cfg)).status,401);
 assert.equal((await worker.fetch(req('/email/search',valid,'POST',origin),cfg)).status,403);
 assert.equal((await worker.fetch(req('/email/search',valid,'POST'),{...cfg,SEARCH_LIMITER:{limit:async({key})=>{keys.push(key);return {success:true}}}})).status,200);
 const hash=Buffer.from(await crypto.subtle.digest('SHA-256',new TextEncoder().encode('owner@example.com'))).toString('hex');
 assert.deepEqual(keys,['tech:email:'+hash]);assert.equal(calls,1);
 // Runtime context is supplied by Cloudflare, never by a request header.
 let lookups=0;globalThis.fetch=async()=>{lookups++;throw Error('network unavailable');};
 const native={access:{aud,getIdentity:async()=>({email:'owner@example.com'})}};
 assert.equal((await worker.fetch(req('/email/',''),cfg,native)).status,200);
 assert.equal(lookups,0);
 assert.equal((await worker.fetch(req('/email/',valid),cfg,{access:{aud:'wrong',getIdentity:async()=>({email:'owner@example.com'})}})).status,401);
 assert.equal((await worker.fetch(req('/email/',''),cfg,{access:{aud,getIdentity:async()=>({})}})).status,401);
 assert.equal((await worker.fetch(req('/email/',valid),{...cfg,ACCESS_DIAGNOSTICS:'true'})).status,401);
 
 }finally{globalThis.fetch=original;}
});

test('optional same-credit source-linked exact image candidates are disabled by default',async()=>{
 const original=globalThis.fetch;let reservations=0,calls=0;
 const cfg={...env,ALLOW_IMAGE_CANDIDATES:'true',MONTHLY_QUOTA:{getByName:()=>({reserve:async()=>{reservations++;return true;}})}};
 const req=request({imageIdentity:{manufacturer:'SKF',designation:'6205-2RS',category:'industrial bearing'}});
 try{
  assert.equal((await worker.fetch(request({imageIdentity:{manufacturer:'SKF',designation:'6205-2RS',category:'industrial bearing'}}),env)).status,400);
  globalThis.fetch=async(u,opts)=>{calls++;const b=JSON.parse(opts.body);assert.equal(b.query,'SKF 6205-2RS industrial bearing');assert.equal(b.include_images,true);assert.equal(b.include_image_descriptions,true);
   return Response.json({images:[{url:'https://example.org/unrelated.png'}],results:[
    {title:'SKF 6205-2RS bearing',url:'https://example.org/product',images:[{url:'https://example.org/p.png',description:'6205-2RS bearing'},{url:'https://127.0.0.1/x.png',description:'6205-2RS'},{url:'https://example.org/opaque.png',description:'SKF logo 6205-2RS'},{url:'https://example.org/wrong-suffix.png',description:'6205-2RSH'},{url:'https://example.org/unclear.png',description:'Bearing'}]},
    {title:'SKF 6205-2RSH bearing',url:'https://example.org/variant',images:['https://example.org/wrong.png']},
    {title:'Other 6205-2RS bearing',url:'https://example.org/other',images:['https://example.org/wrong.png']}
   ]});};
  const out=await worker.fetch(req,cfg);assert.equal(out.status,200);const {results}=await out.json();
  assert.deepEqual(results[0].imageCandidates,[{url:'https://example.org/p.png',sourceUrl:'https://example.org/product',label:'Source-linked image candidate · verify exact model'}]);
  assert.equal(results[1].imageCandidates,undefined);assert.equal(results[2].imageCandidates,undefined);assert.equal(calls,1);assert.equal(reservations,1);
 }finally{globalThis.fetch=original;}
});

test('source-linked image identity preserves slash/decimal variant and rejects ambiguous models',async()=>{
 const original=globalThis.fetch,cfg={...env,ALLOW_IMAGE_CANDIDATES:'true'};
 const base='6205LLU',variant='6205LLU/25.4C3/EM';
 const img=(url,description)=>({url:'https://example.org/'+url+'.png',description});
 const row=(title,images)=>({title,url:'https://example.org/product/'+encodeURIComponent(title),images});
 const run=async designation=>{const r=await worker.fetch(request({imageIdentity:{manufacturer:'NTN',designation,category:'industrial bearing'}}),cfg);assert.equal(r.status,200);return (await r.json()).results;};
 try{
  globalThis.fetch=async()=>Response.json({results:[
   row('NTN (6205LLU).',[img('base','(6205LLU).'),img('slash',variant),img('ambiguous',base+' and '+variant),img('multiple-models',base+' and 6305LLU'),img('decimal',base+'.25'),img('spaced-suffix',base+' C3')]),
   row('NTN '+variant,[img('variant','('+variant+').'),img('base',base),img('ambiguous',variant+' or '+base)]),
   row('NTN '+base+' and '+variant,[img('ambiguous-title',base)]),
   row('NTN '+base+' C3',[img('spaced-title',base)]),
   row('Other '+base,[img('other',base)])
  ]});
  const b=await run(base);assert.deepEqual(b[0].imageCandidates?.map(x=>x.url),['https://example.org/base.png']);assert.ok(b.slice(1).every(x=>!x.imageCandidates));
  const v=await run(variant);assert.deepEqual(v[1].imageCandidates?.map(x=>x.url),['https://example.org/variant.png']);assert.ok(v.filter((_,i)=>i!==1).every(x=>!x.imageCandidates));
 }finally{globalThis.fetch=original;}
});

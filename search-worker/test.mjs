import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';
const origin='https://5cxxpb2yrr-ui.github.io';
const env={ALLOWED_ORIGIN:origin,DISCOVERY_ACCESS_TOKEN:'test-only',TAVILY_API_KEY:'provider-fixture',SEARCH_LIMITER:{limit:async()=>({success:true})}};
const request=(body={query:'Example 123',domain:'example.com'},headers={},method='POST')=>new Request('https://gateway.example/search',{method,headers:{Origin:origin,Authorization:'Bearer test-only','Content-Type':'application/json',...headers},...(method==='POST'?{body:JSON.stringify(body)}:{})});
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
 globalThis.fetch=async (u,opts)=>{calls++;assert.equal(u,'https://api.tavily.com/search');assert.equal(opts.headers.Authorization,'Bearer provider-fixture');const b=JSON.parse(opts.body);assert.deepEqual(b.include_domains,['example.com']);assert.equal(b.query,'Example 123');assert.equal(b.include_raw_content,false);return Response.json({results:[{title:'Fixture',url:'https://example.com/item',content:'a'.repeat(600)},{title:'Unsafe',url:'javascript:alert(1)',content:'x'}]});};
 const response=await worker.fetch(request(),env);assert.equal(response.status,200);assert.equal(response.headers.get('Cache-Control'),'no-store');assert.equal(response.headers.get('Access-Control-Allow-Origin'),origin);
 assert.deepEqual(await response.json(),{results:[{title:'Fixture',url:'https://example.com/item',content:'a'.repeat(200)}]});assert.equal(calls,1);
 globalThis.fetch=async()=>new Response('',{status:503});assert.equal((await worker.fetch(request(),env)).status,502);
 }finally{globalThis.fetch=original;}
});
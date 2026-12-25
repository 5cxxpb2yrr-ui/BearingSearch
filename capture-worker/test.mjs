import test from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import worker,{CAPTURE_BYTES,CAPTURE_TTL,validateCapture} from './worker.mjs';
import {InboxStore} from './storage.mjs';
const origin='https://5cxxpb2yrr-ui.github.io',base='https://private-capture.example',write='w'.repeat(43),review='r'.repeat(43);
function fixture(){
 const db=new DatabaseSync(':memory:');let now=Date.now();
 const sql={exec(query,...args){const st=db.prepare(query);if(/^SELECT/i.test(query)){const rows=st.all(...args);return {toArray:()=>rows,one:()=>rows[0]};}st.run(...args);return {};}};
 const tx=fn=>{db.exec('BEGIN');try{const result=fn();db.exec('COMMIT');return result;}catch(e){db.exec('ROLLBACK');throw e;}};
 const store=new InboxStore(sql,tx,()=>now);
 const env={ALLOWED_ORIGIN:origin,CAPTURE_WRITE_TOKEN:write,CAPTURE_REVIEW_TOKEN:review,CAPTURE_INBOX:{getByName(name){assert.equal(name,'private-owner');return store;}},CAPTURE_LIMITER:{limit:async()=>({success:true})}};
 async function call(path,data={},token=review,o=origin,overrides={}){return worker.fetch(new Request(base+path,{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token,...(o?{Origin:o}:{})},body:JSON.stringify(data),...overrides}),env);}
 return {db,store,env,call,advance:ms=>{now+=ms;}};
}
const png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScLbtAAAAABJRU5ErkJggg==';
test('separate scopes, strict origin, private list/read and one-time acknowledgement',async()=>{
 const f=fixture();assert.equal((await f.call('/capture',{sourceUrl:'https://example.org/photo.png'},review,null)).status,401);
 assert.equal((await f.call('/capture',{sourceUrl:'https://example.org/photo.png'},write,origin)).status,403);
 assert.equal((await f.call('/inbox/list',{},review,'https://evil.example')).status,403);
 assert.equal((await f.call('/inbox/list',{},write)).status,401);
 const preflight=await worker.fetch(new Request(base+'/inbox/list',{method:'OPTIONS',headers:{Origin:origin}}),f.env);assert.equal(preflight.status,204);
 const result=await f.call('/capture',{sourceUrl:'https://example.org/photo.png',mimeType:'image/png',imageBase64:png},write,null);
 assert.equal(result.status,201);assert.equal(result.headers.get('Cache-Control'),'no-store');const {id}=await result.json();
 const listed=await (await f.call('/inbox/list')).json();assert.equal(listed.items.length,1);assert.equal(listed.items[0].imageBase64,undefined);
 const read=await (await f.call('/inbox/read',{id})).json();assert.equal(read.item.imageBase64,png);assert.equal(read.item.sourceUrl,'https://example.org/photo.png');
 assert.equal((await f.call('/inbox/ack',{id},write)).status,401);
 assert.equal((await f.call('/inbox/ack',{id})).status,200);
 assert.equal((await f.call('/inbox/read',{id})).status,404);assert.equal(f.store.list().length,0);
 assert.equal(f.db.prepare('SELECT count(*) AS n FROM chunks').get().n,0);
});
test('size, MIME, private URLs, rate limit, expiry and queue cap',async()=>{
 const f=fixture();
 for(const data of [{sourceUrl:'http://example.org'},{sourceUrl:'https://127.0.0.1'},{sourceUrl:'https://a.local'},{sourceUrl:'https://example.org:8443'},{sourceUrl:'https://user:pass@example.org'},{mimeType:'image/jpeg',imageBase64:png},{mimeType:'image/png',imageBase64:'AAAA'},{sourceUrl:'https://example.org',extra:'nope'}])assert.equal((await f.call('/capture',data,write,null)).status,400);
 const big=Buffer.alloc(CAPTURE_BYTES);Buffer.from([255,216,255]).copy(big);
 const result=await f.call('/capture',{imageBase64:big.toString('base64'),mimeType:'image/jpeg'},write,null);assert.equal(result.status,201);const {id}=await result.json();
 assert.equal(f.store.read(id).imageBase64.length,big.toString('base64').length);
 assert.equal((await f.call('/capture',{imageBase64:Buffer.concat([big,Buffer.from([1])]).toString('base64'),mimeType:'image/jpeg'},write,null)).status,400);
 for(let i=0;i<9;i++)assert.equal((await f.call('/capture',{sourceUrl:'https://example.org/'+i},write,null)).status,201);
 assert.equal((await f.call('/capture',{sourceUrl:'https://example.org/full'},write,null)).status,409);
 f.advance(CAPTURE_TTL+1);assert.equal(f.store.list().length,0);assert.equal(f.db.prepare('SELECT count(*) AS n FROM chunks').get().n,0);
 f.env.CAPTURE_LIMITER.limit=async()=>({success:false});assert.equal((await f.call('/inbox/list')).status,429);
 f.env.CAPTURE_REVIEW_TOKEN=write;assert.equal((await f.call('/inbox/list')).status,503);
});
test('streamed oversized body rejected before parsing',async()=>{
 const f=fixture(),chunk=new Uint8Array(700000).fill(65);let n=0;const stream=new ReadableStream({pull(c){if(n++<4)c.enqueue(chunk);else c.close();}});
 const r=await f.call('/capture',{},write,null,{body:stream,duplex:'half'});assert.equal(r.status,400);assert.equal(f.store.list().length,0);
});

const RELEASE='6.6.10';
const CACHE='bearingsearch-'+RELEASE+'-update-notices-1';
const PRODUCT_IMAGES='bearingsearch-product-images-v1';
const imageURLs=new Set(["https://cdn.radwell.com/productgoogleimages/5622f5c6ee7b47fbb8a0d1af4c78d535.jpg","https://www.burkert.com/var/buerkert/storage/images/3/4/6/4/12124643-12-eng-INT/37e86f17d7d5-6013_002_A_MS_flange_AC10_SG5_epoxy.png","https://www.burkert.com/var/buerkert/storage/images/8/5/6/4/454658-38-eng-INT/3f3e3cc150f6-6213_013_A_EV_20_VA_G3_4_AC10_SG5_EP.png?v=1726224319","https://www.burkert.com/var/buerkert/storage/images/2/9/4/5/6145492-40-eng-INT/99fbea4b661b-0330_051_A_3_2_Brass_withoutcableplug.png","https://www.braecosales.com.au/wp-content/uploads/2021/04/Burkert_0330_Solenoid_Valve_1.jpg","https://www.festo.com/media/catalog/56021_488x366-j.jpg","https://www.festo.com/media/catalog/114926_488x366-j.jpg","https://www.festo.com/media/catalog/236611_488x366-j.jpg","https://www.festo.com/media/catalog/137953_488x366-j.jpg","https://asset.conrad.com/media10/isa/160267/c1/-/en/001895683PI00/festo-magnet-coil-34411-msfg-24-42-50-60-od-42-v-ac-1-pc-s.jpg?x=1200&y=1200&format=jpg&ex=1200&ey=1200&align=center","https://platinum-international.store/wp-content/uploads/2026/04/217923_Product.jpg?v=1777569336","https://en.tpcrobotics.com/upload/product/AQ2_ADQ2%20double%20action%280%29.png","https://media.rs-online.com/image/upload/bo_1.5px_solid_white%2Cb_auto%2Cc_pad%2Cdpr_1.5%2Cf_auto%2Ch_399%2Cq_auto%2Cw_710/c_pad%2Ch_399%2Cw_710/Y0369272-01?pgw=1","https://mromeca.com/web/product/small/gudong/ADQ2.jpg","https://image.makewebeasy.net/makeweb/m_1920x0/b259WGvaw/10Thermometer/H383900497c2e40b2940ee431095e10ebO.jpg","https://assets.rs-online.com/image/upload/v1542711684/70178068.jpg","https://www.materialhandling247.com/images/legacy_images/seweurodrive-ac-motors.jpg","https://cdn.123roulement.com/photos/6205-SKF/A-1-6205-SKF.jpg"]);
const scope=new URL(self.registration.scope),index=new URL('index.html',scope).href,receipt=new URL('__bearingsearch_applied__',scope).href;
const paths=['index.html','manifest.webmanifest','icon.svg','icon-180.png','icon-192.png','icon-512.png','vendor/pdfjs-5.6.205/pdf.min.mjs','vendor/pdfjs-5.6.205/pdf.worker.min.mjs','vendor/pdfjs-5.6.205/LICENSE','vendor/tesseract-7.0.0/LICENSE','vendor/tesseract-7.0.0/eng.traineddata.LICENSE','vendor/tesseract-7.0.0/eng.traineddata.gz','vendor/tesseract-7.0.0/tesseract-core-lstm.js','vendor/tesseract-7.0.0/tesseract-core-lstm.wasm','vendor/tesseract-7.0.0/tesseract.min.js','vendor/tesseract-7.0.0/tesseract.min.js.LICENSE.txt','vendor/tesseract-7.0.0/worker.min.js','vendor/tesseract-7.0.0/worker.min.js.LICENSE.txt'];
const files=paths.map(v=>new URL(v,scope).href);
// WebKit may retain redirect provenance on a cached navigation response.
// Always synthesize a new HTML response from validated bytes, even when the
// exposed redirected flag is false. Never return a network/cache Response
// object directly for a navigation. Only the canonical app shell is eligible.
async function navigationHTML(response){
 if(!response||!response.ok||response.type==='opaque'||response.type==='opaqueredirect'||(response.url&&![scope.href,index].includes(response.url)))throw new Error('Unexpected release HTML response');
 const html=await response.text();
 if(!html.includes('<meta name="bearingsearch-version" content="'+RELEASE+'">'))throw new Error('Release HTML does not match worker');
 const headers=new Headers(response.headers);
 headers.delete('Content-Encoding');headers.delete('Content-Length');headers.delete('Location');
 headers.set('Content-Type','text/html; charset=utf-8');
 return new Response(html,{status:200,headers});
}
async function fetchReleaseHTML(){
 const document=await fetch(new Request(scope.href,{cache:'no-store',redirect:'follow'}));
 if(![scope.href,index].includes(document.url))throw new Error('Unexpected release HTML URL');
 return navigationHTML(document);
}
async function serveNavigation(){
 const cache=await caches.open(CACHE),cached=await cache.match(index);
 if(cached)try{return await navigationHTML(cached);}catch{}
 try{const html=await fetchReleaseHTML();await cache.put(index,html.clone());return html;}catch{}
 return new Response('BearingSearch app shell unavailable. Reconnect and reopen the app. Your saved records are not changed.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'}});
}
self.addEventListener('install',event=>event.waitUntil((async()=>{
 if(self.registration.active&&await caches.has(CACHE))throw new Error("Release cache already exists; bump the version");
 const cache=await caches.open(CACHE);
 try{
  await cache.addAll(files.filter(url=>url!==index).map(url=>new Request(url,{cache:'reload'})));
  await cache.put(index,await fetchReleaseHTML());
  const response=await cache.match(index),html=response&&await response.text();
  if(!html||!html.includes('<meta name="bearingsearch-version" content="'+RELEASE+'">'))throw new Error('Release HTML does not match worker');
 }catch(e){await caches.delete(CACHE);throw e;}
})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{for(const key of await caches.keys())if(key.startsWith('bearingsearch-')&&key!==CACHE&&key!==PRODUCT_IMAGES)await caches.delete(key);await self.clients.claim();})()));
self.addEventListener('message',event=>{
 if(event.data?.type==='GET_RELEASE_INFO'&&event.ports?.[0]){
  event.waitUntil((async()=>{const applied=!!(await (await caches.open(CACHE)).match(receipt));event.ports[0].postMessage({type:'RELEASE_INFO',version:RELEASE,applied});})());return;
 }
 if(event.data?.type==='SKIP_WAITING')event.waitUntil((async()=>{
  // The receipt is only written after an explicit Apply action; the initial
  // automatic installation does not create it.
  const cache=await caches.open(CACHE),html=await cache.match(index);
  if(!html||(await html.text()).indexOf('<meta name="bearingsearch-version" content="'+RELEASE+'">')<0)return;
  await cache.put(receipt,new Response(JSON.stringify({version:RELEASE}),{headers:{'Content-Type':'application/json'}}));
  await self.skipWaiting();
 })());
});
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  // Only cache the fixed public image URLs. No user identifiers or attachments leave the app.
  if(req.method==='GET'&&req.destination==='image'&&imageURLs.has(url.href)){
    event.respondWith((async()=>{const cache=await caches.open(PRODUCT_IMAGES),cached=await cache.match(url.href);if(cached)return cached;
      const response=await fetch(url.href,{mode:'no-cors',credentials:'omit',referrerPolicy:'no-referrer'});
      if(response.ok||response.type==='opaque')try{await cache.put(url.href,response.clone());}catch{}return response;
    })());return;
  }
  if(req.method!=='GET'||url.origin!==scope.origin||!url.pathname.startsWith(scope.pathname))return;
  // Keep a controller's HTML and resources together until an approved update.
  if(req.mode==='navigate'&&(url.pathname===scope.pathname||url.pathname===new URL(index).pathname)){
    event.respondWith(serveNavigation());return;
  }
  if(files.includes(url.href))event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(req))||fetch(req)));
});

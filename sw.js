const CACHE='bearingsearch-5.34.0';
const PRODUCT_IMAGES='bearingsearch-product-images-v1';
const imageURLs=new Set(["https://en.tpcrobotics.com/upload/product/AQ2_ADQ2%20double%20action%280%29.png","https://media.rs-online.com/image/upload/bo_1.5px_solid_white%2Cb_auto%2Cc_pad%2Cdpr_1.5%2Cf_auto%2Ch_399%2Cq_auto%2Cw_710/c_pad%2Ch_399%2Cw_710/Y0369272-01?pgw=1","https://mromeca.com/web/product/small/gudong/ADQ2.jpg"]);
const scope=new URL(self.registration.scope),index=new URL('index.html',scope).href;
const paths=['index.html','manifest.webmanifest','icon.svg','icon-180.png','icon-192.png','icon-512.png','vendor/pdfjs-5.6.205/pdf.min.mjs','vendor/pdfjs-5.6.205/pdf.worker.min.mjs','vendor/pdfjs-5.6.205/LICENSE','vendor/tesseract-7.0.0/LICENSE','vendor/tesseract-7.0.0/eng.traineddata.LICENSE','vendor/tesseract-7.0.0/eng.traineddata.gz','vendor/tesseract-7.0.0/tesseract-core-lstm.js','vendor/tesseract-7.0.0/tesseract-core-lstm.wasm','vendor/tesseract-7.0.0/tesseract.min.js','vendor/tesseract-7.0.0/tesseract.min.js.LICENSE.txt','vendor/tesseract-7.0.0/worker.min.js','vendor/tesseract-7.0.0/worker.min.js.LICENSE.txt'];
const files=paths.map(v=>new URL(v,scope).href);
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(files.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',event=>event.waitUntil((async()=>{for(const key of await caches.keys())if(key.startsWith('bearingsearch-')&&key!==CACHE&&key!==PRODUCT_IMAGES)await caches.delete(key);await self.clients.claim();})()));
self.addEventListener('message',event=>{if(event.data?.type==='SKIP_WAITING')event.waitUntil(self.skipWaiting());});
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
    event.respondWith((async()=>{const cached=await (await caches.open(CACHE)).match(index);if(cached)return cached;return fetch(req);})());return;
  }
  if(files.includes(url.href))event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(req))||fetch(req)));
});

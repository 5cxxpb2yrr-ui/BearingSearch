const CACHE='bearingsearch-5.33.0';
const scope=new URL(self.registration.scope),index=new URL('index.html',scope).href;
const paths=['index.html','manifest.webmanifest','icon.svg','icon-180.png','icon-192.png','icon-512.png','vendor/pdfjs-5.6.205/pdf.min.mjs','vendor/pdfjs-5.6.205/pdf.worker.min.mjs','vendor/pdfjs-5.6.205/LICENSE','vendor/tesseract-7.0.0/LICENSE','vendor/tesseract-7.0.0/eng.traineddata.LICENSE','vendor/tesseract-7.0.0/eng.traineddata.gz','vendor/tesseract-7.0.0/tesseract-core-lstm.js','vendor/tesseract-7.0.0/tesseract-core-lstm.wasm','vendor/tesseract-7.0.0/tesseract.min.js','vendor/tesseract-7.0.0/tesseract.min.js.LICENSE.txt','vendor/tesseract-7.0.0/worker.min.js','vendor/tesseract-7.0.0/worker.min.js.LICENSE.txt'];
const files=paths.map(v=>new URL(v,scope).href);
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(files.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',event=>event.waitUntil((async()=>{for(const key of await caches.keys())if(key.startsWith('bearingsearch-')&&key!==CACHE)await caches.delete(key);await self.clients.claim();})()));
self.addEventListener('message',event=>{if(event.data?.type==='SKIP_WAITING')event.waitUntil(self.skipWaiting());});
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==scope.origin||!url.pathname.startsWith(scope.pathname))return;
  // Keep a controller's HTML and resources together until an approved update.
  if(req.mode==='navigate'&&(url.pathname===scope.pathname||url.pathname===new URL(index).pathname)){
    event.respondWith((async()=>{const cached=await (await caches.open(CACHE)).match(index);if(cached)return cached;return fetch(req);})());return;
  }
  if(files.includes(url.href))event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(req))||fetch(req)));
});

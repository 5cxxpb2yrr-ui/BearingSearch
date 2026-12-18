const CACHE='bearingsearch-5.10.0';
const scope=new URL(self.registration.scope), index=new URL('index.html',scope).href;
const files=['index.html','manifest.webmanifest','icon.svg'].map(v=>new URL(v,scope).href);
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(files.map(url=>new Request(url,{cache:'reload'}))))));
self.addEventListener('activate',event=>event.waitUntil((async()=>{for(const key of await caches.keys())if(key.startsWith('bearingsearch-')&&key!==CACHE)await caches.delete(key);await self.clients.claim();})()));
self.addEventListener('message',event=>{if(event.data?.type==='SKIP_WAITING')self.skipWaiting();});
self.addEventListener('fetch',event=>{const req=event.request,url=new URL(req.url);if(req.method!=='GET'||url.origin!==scope.origin||!url.pathname.startsWith(scope.pathname))return;if(req.mode==='navigate'){event.respondWith((async()=>{try{const response=await fetch(req);if(response.ok)return response;}catch{}return (await (await caches.open(CACHE)).match(index))||Response.error();})());return;}if(files.includes(url.href))event.respondWith(caches.open(CACHE).then(async cache=>(await cache.match(req))||fetch(req)));});

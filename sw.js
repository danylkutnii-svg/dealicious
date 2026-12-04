// Офлайн: оболочка приложения из кэша, данные (скидки/рецепты) — сначала из сети.
const V='dl-v3';
const SHELL=['./','index.html','shim.js','config.js','vendor/supabase.js','manifest.webmanifest','icons/icon-192.png','data/catalog.json','data/recipes.json','data/deals.json','data/history.json'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==location.origin)return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(e.request,c))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('index.html'))))});

// Push-уведомления
self.addEventListener('push',e=>{let d={};try{d=e.data?e.data.json():{}}catch(x){d={body:e.data&&e.data.text()}}
  e.waitUntil(self.registration.showNotification(d.title||'Dealicious',{body:d.body||'',tag:d.tag||'dl',icon:'icons/icon-192.png',badge:'icons/icon-192.png',renotify:true,actions:(d.actions||[]).slice(0,2),data:{url:d.url||'./',aurl:d.aurl||{}}}))});
self.addEventListener('notificationclick',e=>{e.notification.close();const nd=e.notification.data||{};const url=new URL((e.action&&nd.aurl&&nd.aurl[e.action])||nd.url||'./',self.registration.scope).href;
  e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(cs=>{for(const c of cs){if('focus' in c){c.navigate&&c.navigate(url).catch(()=>{});return c.focus()}}return clients.openWindow(url)}))});

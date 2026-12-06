/* JeleBondhu V4 – network-first, explicit freshness enforcement in the page. */
const CACHE="jb-v4-shell-20261206-workflow-v1";
const SHELL=CACHE, DATA="jb-v4-data-20261206-workflow-v1";
const ROOT=["./","index.html","css/jele-v4.css","js/jele-v4.js","offline.html","assets/icon-192.png",
"scientific.html","fisher-legacy.html","workflow.html"];
self.addEventListener("install",e=>{e.waitUntil((async()=>{const c=await caches.open(SHELL);await Promise.allSettled(ROOT.map(p=>c.add(p)));await self.skipWaiting()})())});
self.addEventListener("activate",e=>{e.waitUntil((async()=>{for(const k of await caches.keys()){if(![SHELL,DATA].includes(k))await caches.delete(k)}await self.clients.claim()})())});
self.addEventListener("fetch",e=>{
 const r=e.request;
 if(r.method!=="GET"||new URL(r.url).origin!==self.location.origin)return;
 const u=new URL(r.url),isData=u.pathname.includes("/data/"),isPage=r.mode==="navigate"||/\.html$/.test(u.pathname);
 e.respondWith((async()=>{
   const target=await caches.open(isData?DATA:SHELL);
   try{
     const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),isData?10000:5000);
     const resp=await fetch(r,{signal:ctrl.signal,cache:"no-store"});clearTimeout(timer);
     if(resp.ok){const cacheKey=new Request(u.origin+u.pathname);target.put(cacheKey,resp.clone()).catch(()=>{});}
     return resp;
   }catch(err){
     const old=await target.match(u.origin+u.pathname);
     if(old)return old;
     if(isPage)return await caches.match("offline.html")||new Response("Offline: current data unavailable",{status:503});
     return new Response(JSON.stringify({error:"offline_cache_unavailable",stale:true}),{status:503,headers:{"Content-Type":"application/json"}});
   }
 })());
});

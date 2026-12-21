// Stdio only. Local, volatile Durable Object, no external service bindings.
import {createInterface} from 'node:readline';
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
let mf;
try {
  for await (const line of createInterface({input:process.stdin})) {
    const item=JSON.parse(line);
    if (!mf) {
      mf=new Miniflare(convertV4MiniflareOptions({workers:[{modules:true,
        scriptPath:new URL('../src/ycloud-witness.mjs',import.meta.url).pathname,
        compatibilityDate:'2026-11-20',bindings:{...item,INGRESS_MODE:'authority'},
        durableObjects:{GATE:{className:'YCloudGate',useSQLite:true}}}]}));
      await mf.ready;
      console.log('{}');
    } else {
      const response=await mf.dispatchFetch('https://local.invalid/command',
        {method:'POST',body:item.body,headers:item.headers});
      console.log(JSON.stringify({status:response.status,body:await response.text()}));
    }
  }
} finally {await mf?.dispose();}

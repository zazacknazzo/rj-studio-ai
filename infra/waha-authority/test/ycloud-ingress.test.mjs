import test from 'node:test';
import assert from 'node:assert/strict';
import {Miniflare, convertV4MiniflareOptions} from 'miniflare';
import worker from '../src/ycloud-witness.mjs';

function fixture(bindings={}, receive=async()=>new Response(null,{status:204})) {
  return new Miniflare(convertV4MiniflareOptions({workers:[{
    modules:true,
    scriptPath:new URL('../src/ycloud-witness.mjs',import.meta.url).pathname,
    compatibilityDate:'2026-11-20',
    bindings:{INGRESS_MODE:'vpc',...bindings},
    serviceBindings:{YCLOUD_INGRESS:receive},
    durableObjects:{GATE:{className:'YCloudGate',useSQLite:true}},
  }]}));
}

test('VPC ingress fixes host port path and preserves raw bytes with only signature and content type',async()=>{
  const received=[];
  const mf=fixture({INGRESS_URL:'https://ignored.trycloudflare.com/webhooks/ycloud'},async request=>{
    received.push({
      url:request.url,method:request.method,body:[...new Uint8Array(await request.arrayBuffer())],
      headers:[...request.headers],
    });
    return new Response(null,{status:204});
  });
  const bytes=new TextEncoder().encode('{ "text": "Olá\\n", "spacing":  true }');
  try {
    const response=await mf.dispatchFetch('https://public.example/webhooks/ycloud?target=https://attacker.example',{
      method:'POST',body:bytes,headers:{
        'Content-Type':'application/json; charset=utf-8','YCloud-Signature':'t=123,s=exact',
        Authorization:'Bearer must-stay-local',Cookie:'private=value',
        'X-Livia-Role':'operator','X-Livia-Signature':'must-not-forward',
        'X-Forwarded-Host':'attacker.example',
      },
    });
    assert.equal(response.status,204);
    assert.deepEqual(received,[{
      url:'http://127.0.0.1:8002/webhooks/ycloud',method:'POST',body:[...bytes],
      headers:[
        ['content-length',String(bytes.length)],['content-type','application/json; charset=utf-8'],
        ['host','127.0.0.1:8002'],['ycloud-signature','t=123,s=exact'],
      ],
    }]);
  } finally {await mf.dispose();}
});

test('VPC ingress cannot forward administration or unsupported methods and limits body size',async()=>{
  let calls=0;
  const mf=fixture({},async()=>{calls++;return new Response(null,{status:204});});
  try {
    for(const path of ['/ready','/ops/activate','/admin/summary','/webhooks/ycloud/']) {
      assert.equal((await mf.dispatchFetch('https://public.example'+path,{method:'POST',body:'{}'})).status,404);
    }
    for(const method of ['GET','PUT','DELETE','OPTIONS']) {
      assert.equal((await mf.dispatchFetch('https://public.example/webhooks/ycloud',{method})).status,404);
    }
    assert.equal((await mf.dispatchFetch('https://public.example/webhooks/ycloud',{
      method:'POST',body:new Uint8Array(262145),
    })).status,413);
    assert.equal(calls,0);
    assert.equal((await mf.dispatchFetch('https://public.example/webhooks/ycloud',{
      method:'POST',body:new Uint8Array(262144),
    })).status,204);
    assert.equal(calls,1);
  } finally {await mf.dispose();}
});

test('VPC ingress returns unavailable for connector failure and never follows backend redirects',async()=>{
  for(const outcome of ['unavailable','redirect']) {
    let calls=0;
    const env={INGRESS_MODE:'vpc',YCLOUD_INGRESS:{fetch:async request=>{
      calls++;
      assert.equal(request.redirect,'manual');
      if(outcome==='unavailable')throw new Error('synthetic connector unavailable');
      return Response.redirect('https://attacker.example/',302);
    }}};
    const response=await worker.fetch(new Request('https://public.example/webhooks/ycloud',{
      method:'POST',body:'{}',
    }),env);
    assert.equal(response.status,outcome==='unavailable'?503:302);
    assert.equal(response.headers.get('location'),null);
    assert.equal(calls,1);
  }
});

test('VPC mode cannot fall back to a public target when binding is absent',async()=>{
  const mf=new Miniflare(convertV4MiniflareOptions({workers:[{
    modules:true,scriptPath:new URL('../src/ycloud-witness.mjs',import.meta.url).pathname,
    compatibilityDate:'2026-11-20',bindings:{
      INGRESS_MODE:'vpc',INGRESS_URL:'https://unused.trycloudflare.com/webhooks/ycloud',
    },durableObjects:{GATE:{className:'YCloudGate',useSQLite:true}},
  }]}));
  try {
    assert.equal((await mf.dispatchFetch('https://public.example/webhooks/ycloud',{method:'POST',body:'{}'})).status,503);
  } finally {await mf.dispose();}
});

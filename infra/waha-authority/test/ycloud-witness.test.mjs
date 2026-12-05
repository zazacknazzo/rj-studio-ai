import test from 'node:test';
import assert from 'node:assert/strict';
import {createHmac, randomUUID} from 'node:crypto';
import {Miniflare, convertV4MiniflareOptions} from 'miniflare';

const runtime='synthetic-runtime-key', operator='synthetic-operator-key';
function signed(action, extra={}, role='runtime') {
  const body=JSON.stringify({action,time:Math.floor(Date.now()/1000),
    nonce:randomUUID().replaceAll('-',''),identity:'a'.repeat(64),digest:'b'.repeat(64),...extra});
  return {method:'POST',body,headers:{'Content-Type':'application/json','X-Livia-Role':role,
    'X-Livia-Signature':createHmac('sha256',role==='operator'?operator:runtime).update(body).digest('hex')}};
}
test('YCloud external gate keeps consumed intents across pause and refuses replay', async () => {
  let received;
  const mf=new Miniflare(convertV4MiniflareOptions({workers:[{modules:true,scriptPath:new URL('../src/ycloud-witness.mjs',import.meta.url).pathname,
    compatibilityDate:'2026-11-20',bindings:{RUNTIME_KEY:runtime,OPERATOR_KEY:operator,
    INGRESS_URL:'https://synthetic.trycloudflare.com/webhooks/ycloud',
    DEADLINE_MS:String(Date.now()+60000)},serviceBindings:{INGRESS_TRANSPORT:async request=>{
      received={body:await request.text(),signature:request.headers.get('YCloud-Signature'),
        authorization:request.headers.get('Authorization')}; return new Response(null,{status:204});
    }},durableObjects:{GATE:{className:'YCloudGate',useSQLite:true}}}]}));
  try {
    const send=c=>mf.dispatchFetch('https://example.test/command',c);
    const ingress=await mf.dispatchFetch('https://example.test/webhooks/ycloud',{
      method:'POST',body:'{ "exact": "bytes" }',headers:{'YCloud-Signature':'synthetic-signature',
      'Content-Type':'application/json','Authorization':'must-not-be-forwarded'}});
    assert.equal(ingress.status,204);
    assert.deepEqual(received,{body:'{ "exact": "bytes" }',signature:'synthetic-signature',authorization:null});
    assert.equal((await mf.dispatchFetch('https://example.test/ready')).status,404);
    assert.equal((await send(signed('consume'))).status,409);
    const activation=signed('activate',{},'operator');
    assert.equal((await send(activation)).status,200);
    assert.equal((await send(signed('model'))).status,200);
    assert.equal((await send(signed('model'))).status,409);
    assert.equal((await send(signed('consume'))).status,200);
    assert.equal((await send(signed('consume'))).status,409);
    assert.equal((await send(signed('pause',{},'operator'))).status,200);
    assert.equal((await send(activation)).status,409);
    assert.equal((await send(signed('activate'))).status,403);
    assert.equal((await send(signed('consume',{identity:'c'.repeat(64)}))).status,409);
    assert.equal((await send(signed('activate',{},'operator'))).status,200);
    assert.equal((await send(signed('consume'))).status,409);
    const state=await (await send(signed('status'))).json();
    assert.equal(state.models,1); assert.equal(state.submissions,1);
  } finally { await mf.dispose(); }
});

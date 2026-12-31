import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash, createHmac, randomUUID} from 'node:crypto';
import {Miniflare, convertV4MiniflareOptions} from 'miniflare';
import {YCloudGate,budgetPeriod} from '../src/ycloud-witness.mjs';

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

function policy(at=Date.now()) {
  return {version:1,id:'f'.repeat(32),scope:'a'.repeat(64),operation_mode:'continuous',
    audience:'allowlist',approved_at:at,joint_rollback_accepted:true,
    monthly_model_cap:1000,monthly_submission_cap:1000,
    prior_reservations:{calls:0,tokens:0,microusd:0,source_sha256:'0'.repeat(64)},
    monthly_budget:{version:1,profile:'openai-sol-20261202-brl50-v1',limit_microbrl:50000000,
      configured_at:at,valid_until:Date.UTC(2027,0,2)}};
}
function fixture(deadline=Date.now()-60000, bindings={}) {
  return new Miniflare(convertV4MiniflareOptions({workers:[{modules:true,
    scriptPath:new URL('../src/ycloud-witness.mjs',import.meta.url).pathname,
    compatibilityDate:'2026-11-20',bindings:{RUNTIME_KEY:runtime,OPERATOR_KEY:operator,
      INGRESS_URL:'https://synthetic.trycloudflare.com/webhooks/ycloud',DEADLINE_MS:String(deadline),...bindings},
    durableObjects:{GATE:{className:'YCloudGate',useSQLite:true}}}]}));
}
const identity=i=>i.toString(16).padStart(64,'0');

test('audio uses the same durable monthly pool, unique keys and requires current grant on old runtimes',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    await send('configure',{policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator');
    const audience={version:1,id:'e'.repeat(32),policy_id:p.id,scope:p.scope,
      audience:'customer_initiated',approved_at:Date.now(),approval_sha256:'d'.repeat(64)};
    await send('authorize_audience',{expected_revision:1,authorization:audience},'operator');
    const a={version:1,id:'c'.repeat(32),policy_id:p.id,scope:p.scope,
      audience_authorization_id:audience.id,approved_at:Date.now(),approval_sha256:'b'.repeat(64),
      model:'gpt-transcribe',maximum_seconds:180,maximum_bytes:16777216,
      reservation_microusd:13500,reservation_microbrl:162000,valid_until:p.monthly_budget.valid_until};
    const binding={policy_id:p.id,audience_authorization_id:audience.id,audio_authorization_id:a.id};
    const grant={expected_revision:2,authorization:a};
    assert.equal((await send('authorize_audio',grant)).status,403);
    assert.equal((await send('authorize_audio',{...grant,authorization:{...a,reservation_microbrl:1}},'operator')).status,409);
    assert.equal((await send('authorize_audio',grant,'operator')).status,200);
    let state=await (await send('status')).json();
    assert.deepEqual(state.audio_authorization,a);
    assert.equal(state.monthly_ai_budget.reserved_microbrl,0);
    assert.equal((await send('activate',{policy_id:p.id,audience_authorization_id:audience.id},'operator')).status,409);
    assert.equal((await send('activate',binding,'operator')).status,200);
    assert.equal((await send('model',{...reserve(1),audience_authorization_id:audience.id})).status,409);
    assert.equal((await send('model',{...reserve(1),...binding})).status,200);
    const audio=i=>({...binding,identity:identity(i),model:'gpt-transcribe',media_sha256:'b'.repeat(64),
      duration_ms:1000,media_bytes:32044,amount_microbrl:162000});
    assert.equal((await send('transcribe',{...audio(10),duration_ms:180001})).status,409);
    assert.equal((await send('transcribe',{...audio(10),model:'fake'})).status,409);
    assert.equal((await send('transcribe',audio(10))).status,200);
    assert.equal((await send('transcribe',audio(10))).status,409);
    // Concurrent text/audio reservations all share the same serialized ceiling.
    const results=await Promise.all(Array.from({length:6},(_,i)=>send('model',{...reserve(20+i),...binding})));
    assert.ok(results.some(r=>r.status===409));
    state=await (await send('status')).json();
    const before=state.monthly_ai_budget.reserved_microbrl;
    assert.ok(before<=50000000);
    assert.equal(state.transcriptions,1);
    await send('pause',{},'operator');
    assert.equal((await send('transcribe',audio(11))).status,409);
    await send('activate',binding,'operator');
    assert.equal((await send('transcribe',audio(10))).status,409);
    assert.equal((await send('consume',{...binding,identity:identity(10)})).status,409);
    const after=await (await send('status')).json();
    assert.equal(after.monthly_ai_budget.reserved_microbrl,before);
    assert.deepEqual(after.policy,p);
  } finally {await mf.dispose();}
});

function reserve(i,input_tokens=128000,output_tokens=8192) {
  return {identity:identity(i),policy_id:'f'.repeat(32),input_tokens,output_tokens,
    amount_microbrl:(input_tokens*5+output_tokens*10)*12};
}

test('commercial audience is operator/CAS bound and keeps consumed keys and financial ceiling',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    assert.equal((await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator')).status,200);
    await send('activate',{policy_id:p.id},'operator');
    assert.equal((await send('model',reserve(1))).status,200);
    assert.equal((await send('consume',{identity:identity(1),policy_id:p.id})).status,200);
    const a={version:1,id:'e'.repeat(32),policy_id:p.id,scope:p.scope,
      audience:'customer_initiated',approved_at:Date.now(),approval_sha256:'d'.repeat(64)};
    let before=await (await send('status')).json();
    const grant=()=>({authorization:a,expected_revision:before.revision});
    assert.equal((await send('authorize_audience',grant())).status,403);
    assert.equal((await send('authorize_audience',grant(),'operator')).status,409);
    await send('pause',{},'operator'); before=await (await send('status')).json();
    assert.equal((await send('authorize_audience',{...grant(),expected_revision:before.revision-1},'operator')).status,409);
    assert.equal((await send('authorize_audience',{...grant(),authorization:{...a,scope:'b'.repeat(64)}},'operator')).status,409);
    assert.equal((await send('authorize_audience',grant(),'operator')).status,200);
    const after=await (await send('status')).json();
    assert.deepEqual(after.policy,before.policy);
    assert.deepEqual(after.monthly_ai_budget,before.monthly_ai_budget);
    assert.equal(after.models,before.models); assert.equal(after.submissions,before.submissions);
    assert.deepEqual(after.audience_authorization,a);
    assert.equal((await send('authorize_audience',{...grant(),expected_revision:after.revision},'operator')).status,200);
    assert.equal((await send('authorize_audience',{...grant(),expected_revision:after.revision,
      authorization:{...a,id:'f'.repeat(32)}},'operator')).status,409);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,409);
    const binding={audience_authorization_id:a.id,policy_id:p.id};
    assert.equal((await send('activate',binding,'operator')).status,200);
    assert.equal((await send('model',reserve(2))).status,409);
    assert.equal((await send('model',{...reserve(2),...binding})).status,200);
    assert.equal((await send('consume',{identity:identity(2),policy_id:p.id})).status,409);
    assert.equal((await send('consume',{identity:identity(1),...binding})).status,409);
    assert.equal((await send('consume',{identity:identity(2),...binding})).status,200);
    const results=await Promise.all(Array.from({length:6},(_,i)=>send('model',{...reserve(i+10),...binding})));
    assert.ok(results.some(r=>r.status===409));
    const final=await (await send('status')).json();
    assert.ok(final.monthly_ai_budget.reserved_microbrl<=50000000);
    assert.ok(final.models>=before.models); assert.equal(final.submissions,2);
  } finally { await mf.dispose(); }
});

test('confirmed usage credits once while paused, retains tombstones and frees only the original reserve',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    await send('configure',{policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator');
    await send('activate',{policy_id:p.id},'operator');
    const item=reserve(71,1000,1024);
    assert.equal((await send('model',item)).status,200);
    await send('consume',{identity:item.identity,policy_id:p.id});
    await send('pause',{},'operator');
    const usage={input_tokens:100,output_tokens:20,total_tokens:120,cached_input_tokens:30,
                 cache_write_tokens:10,reasoning_tokens:5};
    const settlement={identity:item.identity,policy_id:p.id,profile:'openai-sol-20261202-confirmed-v1',usage};
    for (const invalid of [{total_tokens:0},{input_tokens:true},{cached_input_tokens:101},
                           {output_tokens:1025,total_tokens:1125},{reasoning_tokens:21}]) {
      assert.equal((await send('settle_model',{...settlement,usage:{...usage,...invalid}})).status,409);
    }
    assert.equal((await send('settle_model',{...settlement,digest:'c'.repeat(64)})).status,409);
    const results=await Promise.all([send('settle_model',settlement),send('settle_model',settlement)]);
    assert.deepEqual(results.map(r=>r.status),[200,200]);
    const first=await results[0].json();
    assert.equal(first.usage_settlement.actual_microbrl,4476);
    assert.equal(first.monthly_ai_budget.reserved_microbrl,4476);
    assert.equal(first.monthly_ai_budget.released_microbrl,item.amount_microbrl-4476);
    assert.equal(first.active,false); assert.equal(first.models,1); assert.equal(first.submissions,1);
    assert.equal((await send('settle_model',{...settlement,usage:{...usage,cached_input_tokens:20}})).status,409);
    await send('activate',{policy_id:p.id},'operator');
    assert.equal((await send('model',item)).status,409);
    assert.equal((await send('consume',{identity:item.identity,policy_id:p.id})).status,409);
    await send('emergency',{},'operator');
    assert.equal((await send('settle_model',settlement)).status,200);
    const state=await (await send('status')).json();
    assert.equal(state.revoked,true); assert.equal(state.active,false);
    assert.equal(state.monthly_ai_budget.reserved_microbrl,4476);
  } finally {await mf.dispose();}
});

test('settlements allow gross reserves beyond BRL50 while net commitment remains bounded',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    await send('configure',{policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator');
    await send('activate',{policy_id:p.id},'operator');
    for(let i=100;i<110;i++) {
      assert.equal((await send('model',reserve(i))).status,200);
      const r=await send('settle_model',{identity:identity(i),policy_id:p.id,
        profile:'openai-sol-20261202-confirmed-v1',usage:{input_tokens:1,output_tokens:1,total_tokens:2,
          cached_input_tokens:0,cache_write_tokens:0,reasoning_tokens:0}});
      assert.equal(r.status,200);
    }
    const state=await (await send('status')).json();
    assert.equal(state.models,10); assert.equal(state.monthly_ai_budget.reserved_microbrl,1440);
    assert.ok(state.monthly_ai_budget.released_microbrl>50000000);
  } finally {await mf.dispose();}
});

test('YCloud real durable continuous budget is CAS-bound and cannot exceed BRL50 under concurrency',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  const configuration={policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]};
  try {
    assert.equal((await send('configure',configuration)).status,403);
    assert.equal((await send('activate',{},'operator')).status,409);
    assert.equal((await send('configure',{...configuration,expected_revision:1},'operator')).status,409);
    assert.equal((await send('configure',configuration,'operator')).status,200);
    let state=await (await send('status')).json();
    assert.equal(state.active,false); assert.equal(state.deadline,null);
    assert.equal((await send('configure',{...configuration,expected_revision:1},'operator')).status,200);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,200);
    assert.equal((await send('model',{...reserve(20),amount_microbrl:1})).status,409);
    assert.equal((await send('model',{...reserve(21),policy_id:'b'.repeat(32)})).status,409);
    const results=await Promise.all(Array.from({length:6},(_,i)=>send('model',reserve(i))));
    assert.equal(results.filter(r=>r.status===200).length,5);
    state=await (await send('status')).json();
    assert.equal(state.models,5); assert.equal(state.monthly_ai_budget.reserved_microbrl,43315200);
    assert.equal((await send('model',reserve(10,111411,1))).status,200);
    assert.equal((await send('model',reserve(11,0,1))).status,409);
    state=await (await send('status')).json();
    assert.equal(state.monthly_ai_budget.reserved_microbrl,49999980);
    const funded=results.findIndex(r=>r.status===200);
    assert.equal((await send('consume',{identity:identity(funded),policy_id:p.id})).status,200);
    assert.equal((await send('consume',{identity:identity(funded),policy_id:p.id})).status,409);
    assert.equal((await send('consume',{identity:identity(99),policy_id:p.id})).status,409);
    assert.equal((await send('model',reserve(12,0,1))).status,409);
    assert.equal((await send('emergency',{},'operator')).status,200);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,409);
    state=await (await send('status')).json();
    assert.equal(state.revoked,true); assert.equal(state.models,6); assert.equal(state.submissions,1);
  } finally {await mf.dispose();}
});

test('YCloud upgrade preserves prior counters and retires legacy UUID submissions without erasure',async()=>{
  const mf=fixture(Date.now()+60000), p=policy(), legacy=randomUUID();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    await send('activate',{},'operator');
    assert.equal((await send('model',{identity:identity(1)})).status,200);
    assert.equal((await send('consume',{identity:legacy})).status,200);
    const paused=await (await send('pause',{},'operator')).json();
    const configuration={policy:p,expected_revision:paused.revision,
      carry:{models:1,submissions:1,microbrl:3600},retired:[{identity:identity(1),submission_key:legacy}]};
    assert.equal((await send('configure',{...configuration,carry:{models:1,submissions:1,microbrl:0}},'operator')).status,409);
    assert.equal((await send('configure',configuration,'operator')).status,200);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,200);
    assert.equal((await send('model',{...reserve(1,0,1)})).status,409);
    assert.equal((await send('consume',{identity:identity(1),policy_id:p.id})).status,409);
    assert.equal((await send('consume',{identity:legacy})).status,409);
    const state=await (await send('status')).json();
    assert.equal(state.models,1); assert.equal(state.submissions,1);
    assert.equal(state.monthly_ai_budget.reserved_microbrl,3600);
    assert.equal(state.monthly_ai_budget.models,1);
  } finally {await mf.dispose();}
});

test('YCloud calendar uses Sao Paulo, preserves old months, and refuses rollback/expired pricing',async()=>{
  const data=new Map();
  const gate=new YCloudGate({storage:{transaction:async fn=>fn({
    get:async k=>structuredClone(data.get(k)),put:async(k,v)=>data.set(k,structuredClone(v))
  })}},{DEADLINE_MS:'1'});
  let at=Date.UTC(2026,11,31,2,59,59); gate.now=()=>at;
  const send=(action,extra={})=>gate.fetch(new Request('https://gate/command',{method:'POST',body:JSON.stringify({
    action,operator:true,nonce:randomUUID().replaceAll('-',''),digest:'b'.repeat(64),...extra})}));
  const p=policy(at);
  assert.equal((await send('configure',{policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]})).status,200);
  await send('activate',{policy_id:p.id});
  assert.equal((await send('model',reserve(1,0,1))).status,200);
  at=Date.UTC(2027,0,1,2,59,59);
  assert.equal(budgetPeriod(at),'2026-12');
  assert.equal((await send('model',reserve(2,0,1))).status,200);
  at+=1000;
  assert.equal(budgetPeriod(at),'2027-01');
  assert.equal((await send('model',reserve(3,0,1))).status,200);
  assert.equal(data.get('month:2026-12').reserved_microbrl,240);
  assert.equal(data.get('month:2027-01').reserved_microbrl,120);
  const settlement={identity:identity(1),policy_id:p.id,profile:'openai-sol-20261202-confirmed-v1',
    usage:{input_tokens:0,output_tokens:0,total_tokens:0,cached_input_tokens:0,
           cache_write_tokens:0,reasoning_tokens:0}};
  assert.equal((await send('settle_model',settlement)).status,200);
  assert.equal(data.get('month:2026-12').reserved_microbrl,120);
  assert.equal(data.get('month:2027-01').reserved_microbrl,120);
  const restarted=new YCloudGate(gate.ctx,{DEADLINE_MS:'1'}); restarted.now=()=>at;
  const retry=await restarted.fetch(new Request('https://gate/command',{method:'POST',body:JSON.stringify({
    action:'settle_model',operator:false,nonce:randomUUID().replaceAll('-',''),digest:'b'.repeat(64),
    ...settlement})}));
  assert.equal(retry.status,200);
  assert.equal(data.get('month:2026-12').reserved_microbrl,120);
  assert.equal((await send('model',reserve(1,0,1))).status,409);
  at-=1000;
  assert.equal((await send('model',reserve(4,0,1))).status,409);
  at=Date.UTC(2027,0,2);
  assert.equal((await send('model',reserve(4,0,1))).status,409);
});

test('YCloud monthly count ceiling does not reset the historical model counter',async()=>{
  const data=new Map();
  const gate=new YCloudGate({storage:{transaction:async fn=>fn({
    get:async k=>structuredClone(data.get(k)),put:async(k,v)=>data.set(k,structuredClone(v))
  })}},{DEADLINE_MS:'1'});
  let at=Date.UTC(2026,11,5,18); gate.now=()=>at;
  const send=(action,extra={})=>gate.fetch(new Request('https://gate/command',{method:'POST',body:JSON.stringify({
    action,operator:true,nonce:randomUUID().replaceAll('-',''),digest:'b'.repeat(64),...extra})}));
  const p=policy(at);
  await send('configure',{policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]});
  await send('activate',{policy_id:p.id});
  // Boundary fixture: do not issue 999 identical setup operations to reach it.
  data.set('state',{...data.get('state'),models:999});
  data.set('month:2026-12',{models:999,submissions:0,reserved_microbrl:119880});
  assert.equal((await send('model',reserve(1,0,1))).status,200);
  assert.equal((await send('model',reserve(2,0,1))).status,409);
  assert.equal(data.get('state').models,1000);
  at=Date.UTC(2027,0,1,3);
  assert.equal((await send('model',reserve(2,0,1))).status,200);
  assert.equal(data.get('state').models,1001);
  const budget=data.get('month:2027-01');
  data.set('month:2027-01',{...budget,submissions:1000});
  assert.equal((await send('consume',{identity:identity(2),policy_id:p.id})).status,409);
});

test('commercial grant survives paused settlement without widening egress or resetting legacy carry',async()=>{
  const mf=fixture(), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    p.prior_reservations={calls:2,tokens:20,microusd:100,source_sha256:'d'.repeat(64)};
    assert.equal((await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:1200},retired:[]},'operator')).status,200);
    const before=await (await send('status')).json();
    const a={version:1,id:'e'.repeat(32),policy_id:p.id,scope:p.scope,
      audience:'customer_initiated',approved_at:Date.now(),approval_sha256:'d'.repeat(64)};
    assert.equal((await send('authorize_audience',{authorization:a,expected_revision:before.revision},'operator')).status,200);
    const binding={audience_authorization_id:a.id,policy_id:p.id};
    assert.equal((await send('activate',binding,'operator')).status,200);
    const item=reserve(221,1000,1024);
    assert.equal((await send('model',{...item,...binding})).status,200);
    assert.equal((await send('pause',{},'operator')).status,200);
    const usage={input_tokens:100,output_tokens:20,total_tokens:120,cached_input_tokens:30,
      cache_write_tokens:10,reasoning_tokens:5};
    const receipt={identity:item.identity,policy_id:p.id,
      profile:'openai-sol-20261202-confirmed-v1',usage};
    assert.equal((await send('settle_model',receipt)).status,200);
    assert.equal((await send('settle_model',receipt)).status,200);
    const after=await (await send('status')).json();
    assert.equal(after.active,false); assert.deepEqual(after.audience_authorization,a);
    assert.deepEqual(after.policy,p); assert.equal(after.models,1); assert.equal(after.submissions,0);
    assert.equal(after.monthly_ai_budget.reserved_microbrl,1200+4476);
    assert.equal((await send('model',{...reserve(222),...binding})).status,409);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,409);
  } finally { await mf.dispose(); }
});

test('company ceiling narrows the monthly policy across concurrent requests',async()=>{
  const mf=fixture(undefined,{COMPANY_BRL:'30'}), p=policy();
  const send=(action,extra={},role='runtime')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    assert.equal((await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator')).status,200);
    assert.equal((await send('activate',{policy_id:p.id},'operator')).status,200);
    const results=await Promise.all(Array.from({length:6},(_,i)=>send('model',reserve(i))));
    assert.equal(results.filter(r=>r.status===200).length,3);
    const state=await (await send('status')).json();
    assert.equal(state.monthly_ai_budget.limit_microbrl,30000000);
    assert.equal(state.monthly_ai_budget.reserved_microbrl,25989120);
  } finally {await mf.dispose();}
});

test('dedicated installation pins policy, new money and shared number allowance',async()=>{
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:'a'.repeat(64), COMPANY_BRL:'30'});
  const send=(action,extra={},role='operator')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    const p=policy(), grant={policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]};
    assert.equal((await send('activate')).status,409);
    assert.equal((await send('configure',{...grant,policy:{...p,scope:'b'.repeat(64)}})).status,409);
    const result=await (await send('configure',grant)).json();
    assert.equal(result.monthly_ai_budget.limit_microbrl,30000000);
    assert.equal(result.monthly_ai_budget.reserved_microbrl,0);
    const bind={policy_id:p.id,expected_revision:1,period:result.monthly_ai_budget.period,used:999};
    assert.equal((await send('activate',bind)).status,409);
    assert.equal((await send('authorize_audience')).status,409);
    assert.equal((await send('bind_service_allowance',bind,'runtime')).status,403);
    assert.equal((await send('bind_service_allowance',bind)).status,200);
    assert.equal((await send('bind_service_allowance',{...bind,used:0,expected_revision:2})).status,409);
    assert.equal((await send('activate',bind)).status,200);
    assert.equal((await send('model',reserve(1),'runtime')).status,200);
    assert.equal((await send('consume',reserve(1),'runtime')).status,200);
    assert.equal((await send('model',reserve(2),'runtime')).status,409);
    await send('pause');
    assert.equal((await send('configure',{...grant,expected_revision:4,policy:policy()})).status,409);
    const after=await (await send('status')).json();
    assert.equal(after.submissions,1);
    assert.ok(after.monthly_ai_budget.reserved_microbrl>0);
  } finally {await mf.dispose();}
});

test('human replies need operator signature, current scope, active grant and available service',async()=>{
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:'a'.repeat(64), COMPANY_BRL:'30'});
  const send=(action,extra={},role='operator')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    const p=policy();
    const setup=await (await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]})).json();
    const bind={policy_id:p.id,expected_revision:1,period:setup.monthly_ai_budget.period,used:998};
    assert.equal((await send('bind_service_allowance',bind)).status,200);
    const grant={policy_id:p.id,scope:p.scope,expected_revision:2,expected_submissions:0,actor:identity(7)};
    assert.equal((await send('manual',grant)).status,409);
    const active=await (await send('activate',bind)).json();
    grant.expected_revision=active.revision;
    assert.equal(active.manual_version,1);
    assert.equal((await send('manual',grant,'runtime')).status,403);
    for (const change of [{scope:identity(2)},{actor:''},{expected_revision:0},{expected_submissions:1}])
      assert.equal((await send('manual',{...grant,...change})).status,409);
    assert.deepEqual((await Promise.all([send('manual',grant),send('manual',grant)])).map(r=>r.status).sort(),[200,409]);
    grant.expected_submissions=1;
    assert.equal((await send('manual',grant)).status,409);
    assert.equal((await send('consume',grant)).status,409);
    assert.equal((await send('manual',{...grant,identity:identity(2)})).status,200);
    assert.equal((await send('manual',{...grant,expected_submissions:2,identity:identity(3)})).status,409);
    assert.equal((await send('model',reserve(3),'runtime')).status,409);
    const after=await (await send('status')).json();
    assert.equal(after.submissions,2);
    assert.equal(after.monthly_ai_budget.submissions,2);
    assert.equal(after.models,0);
    assert.equal(after.monthly_ai_budget.reserved_microbrl,0);
  } finally {await mf.dispose();}
});

test('pilot binds model, wire and operator grant to the dedicated roster',async()=>{
  const scope='a'.repeat(64), people=[identity(1),identity(2),identity(3)];
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:scope,COMPANY_BRL:'30',PILOT_ROSTER:JSON.stringify(people)});
  const send=(action,extra={},role='operator')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    const p=policy();
    const setup=await (await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]})).json();
    assert.deepEqual(setup.pilot_roster,people.sort());
    const bind={policy_id:p.id,expected_revision:1,period:setup.monthly_ai_budget.period,used:4};
    assert.equal((await send('bind_service_allowance',bind)).status,200);
    const active=await (await send('activate',bind)).json();
    const a={...reserve(1),scope,participant:people[0]};
    for(const participant of [undefined,identity(9)])
      assert.equal((await send('model',{...a,participant},'runtime')).status,409);
    assert.equal((await send('model',a,'runtime')).status,200);
    assert.equal((await send('consume',{...a,participant:people[1]},'runtime')).status,409);
    const ok=await (await send('consume',a,'runtime')).json();
    assert.equal(ok.pilot_grant.participant,people[0]);
    assert.equal((await send('consume',a,'runtime')).status,409);
    const m={policy_id:p.id,scope,expected_revision:active.revision,expected_submissions:1,
      actor:identity(7),participant:identity(9)};
    assert.equal((await send('manual',m)).status,409);
    assert.equal((await send('manual',{...m,participant:people[1]})).status,200);
    assert.equal((await (await send('status')).json()).submissions,2);
  } finally {await mf.dispose();}
});

test('broken pilot configuration never prevents signed emergency or pause',async()=>{
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:'a'.repeat(64),COMPANY_BRL:'30',PILOT_ROSTER:'[]'});
  const send=action=>mf.dispatchFetch('https://example.test/command',signed(action,{},'operator'));
  try {
    assert.equal((await send('activate')).status,409);
    assert.equal((await (await send('pause')).json()).active,false);
    assert.equal((await (await send('emergency')).json()).revoked,true);
  } finally {await mf.dispose();}
});
test('migrate under pause',async()=>{
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:'a'.repeat(64), COMPANY_BRL:'30'});
  const send=(action,extra={},role='operator')=>mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    const p=policy(), grant={policy:p,expected_revision:0,carry:{models:0,submissions:0,microbrl:0},retired:[]};
    assert.equal((await send('activate')).status,409);
    assert.equal((await send('configure',{...grant,policy:{...p,scope:'b'.repeat(64)}})).status,409);
    const result=await (await send('configure',grant)).json();
    assert.equal(result.monthly_ai_budget.limit_microbrl,30000000);
    assert.equal(result.monthly_ai_budget.reserved_microbrl,0);
    const bind={policy_id:p.id,expected_revision:1,period:result.monthly_ai_budget.period,used:27};
    assert.equal((await send('activate',bind)).status,409);
    assert.equal((await send('authorize_audience')).status,409);
    assert.equal((await send('bind_service_allowance',bind,'runtime')).status,403);
    assert.equal((await send('bind_service_allowance',bind)).status,200);
    assert.equal((await send('bind_service_allowance',{...bind,used:0,expected_revision:2})).status,409);
    assert.equal((await send('activate',bind)).status,200);
    assert.equal((await send('model',reserve(1),'runtime')).status,200);
    assert.equal((await send('consume',reserve(1),'runtime')).status,200);
    const a=await (await send('pause')).json();
    const args={expected_revision:a.revision,models:1,submissions:1,period:bind.period,policy_id:p.id,limit:30000000,reserved:a.monthly_ai_budget.reserved_microbrl};
    assert.equal((await send('migrate_luna',args,'runtime')).status,403);
    assert.equal((await send('migrate_luna',{...args,reserved:0})).status,409);
    const r=await send('migrate_luna',args);
    assert.equal(r.status,200);
    const b=await r.json();
    assert.deepEqual(b.monthly_ai_budget,a.monthly_ai_budget);
    assert.deepEqual(b.service,a.service);
    assert.equal(b.active,false);
    assert.equal((await send('migrate_luna',args)).status,409);
    assert.equal((await send('activate',bind)).status,200);
    const req={...reserve(2,100,20),amount_microbrl:420};
    assert.equal((await send('model',{...req,identity:identity(1)},'runtime')).status,409);
    assert.equal((await send('model',req,'runtime')).status,200);
    const second={...req,attempt:2,digest:'e'.repeat(64)};
    const usage={input_tokens:10,output_tokens:2,total_tokens:12,cached_input_tokens:0,
                 cache_write_tokens:0,reasoning_tokens:0};
    const receipt={...req,profile:'openai-luna-20261221-confirmed-v1',usage};
    assert.equal((await send('model',second,'runtime')).status,409);
    assert.equal((await send('settle_model',receipt,'runtime')).status,200);
    for (const attempt of [1,3,'2',null]) {
      assert.equal((await send('model',{...second,attempt},'runtime')).status,409);
    }
    const grants=await Promise.all([send('model',second,'runtime'),send('model',second,'runtime')]);
    assert.deepEqual(grants.map(r=>r.status).sort(),[200,409]);
    assert.equal((await send('consume',second,'runtime')).status,409);
    assert.equal((await send('settle_model',{...receipt,attempt:2},'runtime')).status,409);
    const proof={...receipt,...second};
    const settled=await (await send('settle_model',proof,'runtime')).json();
    assert.equal(settled.usage_settlement.attempt,2);
    assert.equal(settled.models,3);
    assert.equal(settled.monthly_ai_budget.reserved_microbrl,args.reserved+48);
    assert.deepEqual((await (await send('settle_model',proof,'runtime')).json()).monthly_ai_budget,
                     settled.monthly_ai_budget);
    assert.equal((await send('consume',req,'runtime')).status,200);
    assert.equal((await send('model',second,'runtime')).status,409);
    assert.equal((await send('consume',req,'runtime')).status,409);
    for (const i of [3,4]) {
      const item={...req,identity:identity(i)};
      assert.equal((await send('model',item,'runtime')).status,200);
      assert.equal((await send('settle_model',{...receipt,...item},'runtime')).status,200);
      if (i===3) assert.equal((await send('consume',item,'runtime')).status,200);
      else { await send('pause'); await send('activate',bind); }
      assert.equal((await send('model',{...item,attempt:2},'runtime')).status,409);
    }
  } finally {await mf.dispose();}
});

test('Luna C binds four grants to one turn, one participant and one submission',async()=>{
  const people=[identity(90),identity(91)];
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:'a'.repeat(64),COMPANY_BRL:'30',PILOT_ROSTER:JSON.stringify(people)});
  const send=(action,extra={},role='runtime')=>
    mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  try {
    const p=policy();
    p.monthly_budget.profile='openai-luna-20261221-brl50-v1';
    const configured=await (await send('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]},'operator')).json();
    const bind={policy_id:p.id,expected_revision:1,period:configured.monthly_ai_budget.period,used:0};
    assert.equal((await send('bind_service_allowance',bind,'operator')).status,200);
    assert.equal((await send('activate',bind,'operator')).status,200);
    const base={...reserve(1,100,20),scope:p.scope,participant:people[0],amount_microbrl:420};
    const model=fields=>send('model',{...base,...fields});
    const proof={profile:'openai-luna-20261221-confirmed-v1',usage:{
      input_tokens:10,output_tokens:2,total_tokens:12,cached_input_tokens:0,
      cache_write_tokens:0,reasoning_tokens:0}};
    const settle=fields=>send('settle_model',{...base,...fields,...proof});
    for (const purpose of [null,2,'audit','correction','reaudit','editor','']) {
      assert.equal((await model({purpose})).status,409);
    }
    const stages=['generation','audit','correction','reaudit'];
    for (const [index,purpose] of stages.entries()) {
      const item={purpose,digest:identity(index+11)};
      if (index) assert.equal((await model({...item,participant:people[1]})).status,409);
      // Drain each Miniflare response as it resolves, before awaiting its peer.
      const requestGrant=async()=>{
        const response=await model(item);
        const body=await response.text();
        return {status:response.status,body};
      };
      const grants=await Promise.all([requestGrant(),requestGrant()]);
      assert.deepEqual(grants.map(r=>r.status).sort(),[200,409]);
      const granted=JSON.parse(grants.find(r=>r.status===200).body);
      assert.deepEqual(granted.model_grant,{...item,identity:base.identity});
      assert.equal((await send('consume',base)).status,409);
      assert.equal((await settle({digest:item.digest})).status,409);
      assert.equal((await settle({...item,attempt:2})).status,409);
      if (index<3) assert.equal((await model({purpose:stages[index+1]})).status,409);
      const settled=await (await settle(item)).json();
      assert.equal(settled.usage_settlement.purpose,purpose);
      assert.equal(settled.monthly_ai_budget.reserved_microbrl,(index+1)*24);
      assert.deepEqual((await (await settle(item)).json()).monthly_ai_budget,settled.monthly_ai_budget);
      assert.equal((await model({attempt:2})).status,409);
      assert.equal((await model({})).status,409);
    }
    const consume=()=>send('consume',base);
    assert.deepEqual((await Promise.all([consume(),consume()])).map(r=>r.status).sort(),[200,409]);
    const other={identity:identity(2),purpose:'generation'};
    assert.equal((await model(other)).status,200);
    await send('pause',{},'operator');
    assert.equal((await settle(other)).status,200);
    await send('activate',bind,'operator');
    assert.equal((await model({...other,purpose:'audit'})).status,409);
    const final=await (await send('status')).json();
    assert.equal(final.models,5);
    assert.equal(final.submissions,1);
    assert.equal(final.monthly_ai_budget.reserved_microbrl,120);
  } finally {await mf.dispose();}
});

test('private authority requires the bound owner, both Luna receipts and fresh operator consent',async()=>{
  const owner=identity(77), p=policy();
  p.monthly_budget.profile='openai-luna-20261221-brl50-v1';
  const mf=fixture(Date.now()+60000,{INGRESS_MODE:'authority',INSTALLATION_ID:'1'.repeat(32),
    INSTALLATION_SCOPE:p.scope,COMPANY_BRL:'30',OWNER_PARTICIPANT:owner,
    GUEST_PARTICIPANT:identity(78),GUEST_UNTIL_MS:String(Date.now()+120000)});
  const send=(action,extra={},role='runtime')=>
    mf.dispatchFetch('https://example.test/command',signed(action,extra,role));
  const op=(action,fields)=>send(action,fields,'operator');
  const read=async()=> (await send('status')).json();
  const refuses=async response=>assert.equal((await response).status,409);
  try {
    const configured=await (await op('configure',{policy:p,expected_revision:0,
      carry:{models:0,submissions:0,microbrl:0},retired:[]})).json();
    const bind={policy_id:p.id,expected_revision:1,period:configured.monthly_ai_budget.period,used:9};
    assert.equal((await op('bind_service_allowance',bind)).status,200);
    const session={id:'c'.repeat(32),until_ms:Date.now()+60000,max_calls:2,
      max_submissions:1,max_microbrl:840};
    const transition=async(mode,roster)=>{
      const channel=identity(50);
      const digest=createHash('sha256').update(['audience-v1',p.scope,channel,1,mode,...roster].join(':')).digest('hex');
      return op('transition',{policy_id:p.id,expected_revision:2,previous:p.scope,
        next_audience:{digest,channel,epoch:1,mode,roster}});
    };
    await refuses(op('activate',{...bind,expected_revision:2,owner_session:session}));
    await refuses(transition('inbound',[owner]));
    await refuses(transition('list',[identity(78)]));
    await refuses(transition('list',[owner,identity(78)]));
    const state=await (await transition('list',[owner])).json();
    const grant={policy_id:p.id,expected_revision:state.revision,audience_scope:state.audience_revision.digest};
    await refuses(op('activate',grant));
    for (const override of [{max_calls:101},{max_microbrl:10444801},{max_submissions:51},
      {until_ms:Date.now()-1},{until_ms:Date.now()+8000000},{id:null},{max_calls:0},
      {operator_replies:1},{operator_replies:"true"},{operator_replies:true,extra:1}])
      await refuses(op('activate',{...grant,owner_session:{...session,...override}}));
    const activation={...grant,owner_session:session};
    await refuses(op('activate',{...activation,expected_revision:2}));
    assert.equal((await op('activate',activation)).status,200);
    const base={...reserve(1,100,20),scope:p.scope,participant:owner,amount_microbrl:420,
      session_id:session.id,audience_scope:grant.audience_scope};
    const model=(fields={})=>send('model',{...base,purpose:'generation',...fields});
    await refuses(model({participant:identity(78)}));
    await refuses(model({session_id:undefined}));
    await refuses(model({purpose:undefined}));
    await refuses(model({input_tokens:300,amount_microbrl:1020}));
    const manual={...base,actor:identity(90),expected_revision:grant.expected_revision+1,
      expected_submissions:0};
    await refuses(op('manual',manual));
    assert.equal((await read()).models,0);
    const proof={profile:'openai-luna-20261221-confirmed-v1',usage:{
      input_tokens:10,output_tokens:2,total_tokens:12,cached_input_tokens:0,
      cache_write_tokens:0,reasoning_tokens:0}};
    for(const purpose of ['generation','audit']){
      assert.equal((await model({purpose})).status,200);
      await refuses(send('consume',base));
      assert.equal((await send('settle_model',{...base,purpose,...proof})).status,200);
    }
    await refuses(model({identity:identity(4)}));
    await refuses(send('consume',{...base,session_id:undefined}));
    await refuses(send('consume',{...base,participant:identity(78)}));
    assert.equal((await send('consume',base)).status,200);
    await refuses(send('consume',base));
    const final=await read();
    assert.equal(final.owner_version,1);
    assert.deepEqual(final.owner_usage,{calls:2,submissions:1,microbrl:840});
    assert.equal(final.monthly_ai_budget.reserved_microbrl,48);
    assert.equal((await op('pause')).status,200);
    const next={...activation,expected_revision:(await read()).revision};
    await refuses(op('activate',next));
    await refuses(op('activate',{...next,owner_session:undefined}));
    const brief={...session,id:'a'.repeat(32),until_ms:Date.now()+400};
    assert.equal((await op('activate',{...next,owner_session:brief})).status,200);
    await refuses(model({identity:identity(4)}));
    await new Promise(resolve=>setTimeout(resolve,500));
    assert.equal((await read()).active,false);
    await refuses(model({identity:identity(4),session_id:brief.id}));
    assert.equal((await read()).submissions,1);
    // The operator must opt into a new one-shot session. A manual reply shares
    // both the free allowance and the window ceiling with audited replies.
    const assisted={...session,id:'b'.repeat(32),operator_replies:true,max_submissions:2};
    const paused=await read();
    assert.equal(paused.owner_replies_version,1);
    const result=await (await op('activate',{...grant,owner_session:assisted,
      expected_revision:paused.revision})).json();
    assert.deepEqual(result.owner_session,assisted);
    const reply={...manual,session_id:assisted.id,expected_revision:result.revision,
      expected_submissions:1,identity:identity(3)};
    assert.equal((await send('manual',reply)).status,403);
    for(const fields of [{participant:identity(78)},{session_id:brief.id},{session_id:undefined},
      {expected_submissions:0},{expected_revision:paused.revision},{actor:''}])
      await refuses(op('manual',{...reply,...fields}));
    const accepted=await (await op('manual',reply)).json();
    assert.deepEqual(accepted.owner_usage,{calls:0,submissions:1,microbrl:0});
    assert.equal(accepted.monthly_ai_budget.submissions,2);
    await refuses(op('manual',{...reply,expected_submissions:2}));
    const auto={...base,identity:identity(4),session_id:assisted.id};
    for(const purpose of ['generation','audit']){
      assert.equal((await model({...auto,purpose})).status,200);
      assert.equal((await send('settle_model',{...auto,purpose,...proof})).status,200);
    }
    assert.equal((await send('consume',auto)).status,200);
    await refuses(op('manual',{...reply,identity:identity(5),expected_submissions:3}));
    const closed=await read();
    assert.deepEqual(closed.owner_usage,{calls:2,submissions:2,microbrl:840});
    assert.equal(closed.monthly_ai_budget.submissions,3);
    assert.equal((await op('pause')).status,200);
    await refuses(op('manual',{...reply,identity:identity(6),expected_submissions:3}));
    const invite={...session,id:'d'.repeat(32),guest:identity(78),until_ms:Date.now()+1300};
    const open={...grant,expected_revision:(await read()).revision};
    for(const bad of [{guest:identity(79)},{guest:owner},{guest:null},{guest:[identity(78)]},
      {operator_replies:true},{until_ms:Date.now()+180000}])
      await refuses(op('activate',{...open,owner_session:{...invite,...bad}}));
    const acceptedInvite=await (await op('activate',{...open,owner_session:invite})).json();
    assert.deepEqual(acceptedInvite.owner_session,invite);
    const inbound={...base,identity:identity(7),session_id:invite.id,participant:invite.guest};
    await refuses(model({...inbound,participant:identity(79)}));
    await refuses(model({...inbound,session_id:session.id}));
    await refuses(op('manual',{...reply,...inbound,expected_revision:acceptedInvite.revision,
      expected_submissions:3}));
    for(const purpose of ['generation','audit']){
      assert.equal((await model({...inbound,purpose})).status,200);
      assert.equal((await send('settle_model',{...inbound,purpose,...proof})).status,200);
    }
    await refuses(send('consume',{...inbound,participant:owner}));
    assert.equal((await send('consume',inbound)).status,200);
    assert.deepEqual((await read()).owner_usage,{calls:2,submissions:1,microbrl:840});
    await new Promise(resolve=>setTimeout(resolve,1350));
    assert.equal((await read()).active,false);
    await refuses(model({...inbound,identity:identity(8)}));
  } finally {await mf.dispose();}
});

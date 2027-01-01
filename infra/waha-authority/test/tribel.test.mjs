import test from "node:test";
import assert from "node:assert/strict";
import {createHmac,sign,verify} from "node:crypto";
import {fixture,stable,nonce} from "./tribel-fixture.mjs";

const key=()=>nonce()+nonce();
const month=()=>{
  const date=new Intl.DateTimeFormat("en-CA",{timeZone:"America/Sao_Paulo",month:"2-digit",year:"numeric"});
  const parts=Object.fromEntries(date.formatToParts(Date.now()).map(p=>[p.type,p.value]));
  return parts.year+"-"+parts.month;
};

async function session(t) {
  const f=await fixture();
  t.after(f.close);
  const tenant=nonce(),channel=nonce(),participant=key(),policy=key(),epoch=nonce();
  const grant={channel,policy,epoch,revision:0,until:Date.now()+60000,cap:90000,calls:10,sends:10};
  const send={channel,policy,epoch,kind:"send",month:month(),id:key(),participant,wire:key(),cost:0};
  const request=async(action,args,role="runtime",overrides={})=>{
    const payload={v:7,at:Date.now(),installation:f.instance,nonce:nonce(),action,args,tenant,role,...overrides};
    const body=stable(payload);
    const signature=role==="operator"?sign(null,Buffer.from(body),f.operator.privateKey).toString("hex")
      :createHmac("sha256",f.runtime).update(body).digest("hex");
    const [status,reply]=await f.post(body,signature);
    if (reply.payload) {
      assert.equal(status,200);
      assert(verify(null,Buffer.from(stable(reply.payload)),f.worker.publicKey,Buffer.from(reply.signature,"hex")));
      assert.equal(reply.payload.nonce,payload.nonce);
      assert.equal(reply.payload.action,action);
      assert.equal(reply.payload.tenant,payload.tenant);
    }
    return {status,...reply.payload};
  };
  return {request,grant,send,tenant};
}
function proof(packet,cost=0) {
  return {id:packet.id,kind:packet.kind,wire:packet.wire,cost,receipt:key()};
}

test("V7 only a separate operator can grant, fresh one-use challenges and binding",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  assert.equal((await r("consume",s)).reason,"closed");
  assert.equal((await r("approve",g)).reason,"approval");
  assert.equal((await r("approve",g,"runtime",{role:"operator"})).status,403);
  assert.equal((await r("approve",g,"operator",{at:Date.now()-30000})).status,403);
  assert.equal((await r("approve",g,"operator",{installation:key()})).status,403);
  const packet={at:Date.now(),nonce:nonce()};
  assert((await r("approve",g,"operator",packet)).ok);
  assert.equal((await r("approve",g,"operator",packet)).reason,"replay");
  assert.equal((await r("consume",s,"runtime",{tenant:nonce()})).reason,"closed");
  for(const change of [{epoch:nonce()},{policy:key()},{channel:nonce()},{month:"2023-11"}]){
    assert.equal((await r("consume",{...s,...change})).reason,"closed");
  }
  assert((await r("pause",{epoch:s.epoch})).ok);
  assert.equal((await r("consume",s)).reason,"closed");
  assert.equal((await r("approve",g,"operator")).reason,"approval");
});

test("V7 unknown delivery never rolls back a claim or a revocation",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  assert((await r("approve",g,"operator")).ok);
  const batch=await Promise.all(Array.from({length:9},()=>r("consume",s)));
  assert.equal(batch.filter(res=>res.ok).length,1);
  const before=(await r("status",{})).state;
  assert.equal(before.pending.id,s.id);
  assert.equal((await r("consume",{...s,id:key()})).reason,"pending");
  assert.equal((await r("settle",{...proof(s),wire:key()})).reason,"receipt");
  assert.equal((await r("approve",{...g,revision:1,epoch:nonce()},"operator")).reason,"approval");
  assert(!(await r("reconcile",proof(s),"operator")).ok);
  assert((await r("settle",proof(s))).ok);
  assert.equal((await r("consume",s)).reason,"duplicate");
  assert((await r("stop",{participant:s.participant})).ok);
  const epoch=nonce();
  assert((await r("approve",{...g,epoch,revision:1},"operator")).ok);
  assert.equal((await r("consume",{...s,epoch,id:key()})).reason,"stopped");
});

test("V7 tenant and global holds remain effective after rotation",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  const model={...s,kind:"model",cost:80000};
  assert((await r("approve",g,"operator")).ok);
  assert((await r("consume",model)).ok);
  assert.equal((await r("settle",proof(model,80001))).reason,"receipt");
  assert((await r("settle",proof(model,70000))).ok);
  const other={tenant:nonce()},epoch=nonce();
  assert((await r("approve",{...g,epoch,revision:1},"operator")).ok);
  assert.equal((await r("consume",{...model,id:key(),cost:20001,epoch})).reason,"budget");
  assert((await r("approve",g,"operator",other)).ok);
  assert.equal((await r("consume",{...model,cost:30001},"runtime",other)).reason,"budget");
  assert((await r("consume",{...model,cost:30000},"runtime",other)).ok);
  assert.equal((await r("status",{})).state.committed,70000);
});

test("V7 a refusal consumes the challenge even before activation",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  const packet={at:Date.now(),nonce:nonce()};
  assert.equal((await r("consume",s,"runtime",packet)).reason,"closed");
  assert((await r("approve",g,"operator")).ok);
  assert.equal((await r("consume",s,"runtime",packet)).reason,"replay");
  assert.equal((await r("status",{})).state.pending,null);
  assert((await r("consume",s)).ok);
});

test("V7 retirement defeats delayed approval and cannot revive older epochs",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  assert((await r("retire",{epoch:s.epoch})).ok);
  assert.equal((await r("approve",g,"operator")).reason,"retired");
  const b=nonce(),c=nonce();
  assert((await r("approve",{...g,epoch:b},"operator")).ok);
  assert((await r("approve",{...g,epoch:c,revision:1},"operator")).ok);
  assert((await r("retire",{epoch:b})).ok);
  assert((await r("status",{})).state.active);
  assert.equal((await r("approve",{...g,epoch:b,revision:2},"operator")).reason,"retired");
  assert((await r("retire",{epoch:c})).ok);
  assert.equal((await r("status",{})).state.active,false);
});

test("V7 independent final evidence while paused has no replay path",async t=>{
  const {request:r,grant:g,send:s}=await session(t);
  assert((await r("approve",g,"operator")).ok);
  assert((await r("consume",s)).ok);
  const target={kind:"send",id:s.id,wire:s.wire};
  const outcome={...target,proof:key(),cost:0};
  assert(!(await r("resolve",outcome,"operator")).ok);
  assert((await r("retire",{epoch:g.epoch})).ok);
  assert(!(await r("resolve",outcome)).ok);
  assert(!(await r("resolve",{...outcome,wire:key()},"operator")).ok);
  assert(!(await r("resolve",outcome,"operator")).ok);
  assert((await r("stage",outcome)).ok);
  assert(!(await r("commit",outcome)).ok);
  assert((await r("resolve",outcome,"operator")).ok);
  assert((await r("status",{})).state.pending);
  assert(!(await r("settle",proof(s))).ok);
  const replacement={...outcome,proof:key()};
  assert((await r("stage",replacement)).ok);
  assert(!(await r("commit",outcome)).ok);
  assert(!(await r("commit",replacement)).ok);
  assert((await r("resolve",replacement,"operator")).ok);
  assert(!(await r("commit",replacement,"operator")).ok);
  assert((await r("commit",replacement)).ok);
  assert.equal((await r("inspect",target)).state.decision.proof,replacement.proof);
  assert(!(await r("resolve",outcome,"operator")).ok);
  const absent={...outcome,id:key(),proof:key()};
  assert((await r("stage",absent)).ok);
  assert((await r("resolve",absent,"operator")).ok);
  assert(!(await r("approve",{...g,epoch:nonce(),revision:2},"operator")).ok);
  assert((await r("commit",absent)).ok);
  const epoch=nonce();
  assert((await r("approve",{...g,epoch,revision:2},"operator")).ok);
  assert.equal((await r("consume",{...s,id:absent.id,epoch})).reason,"duplicate");
});

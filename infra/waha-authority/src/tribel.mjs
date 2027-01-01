// Separate from the pilot. A central Durable Object owns all company and
// platform ceilings. No names, addresses, payloads or provider keys in its schema.
import { DurableObject } from "cloudflare:workers";

const encoder = new TextEncoder();
const hex = a => [...new Uint8Array(a)].map(x => x.toString(16).padStart(2, "0")).join("");
const decode = s => Uint8Array.from(s.match(/../g), h => parseInt(h,16));
const key = (v, n=32) => typeof v === "string" && v.length === n && /^[a-f0-9]+$/.test(v);
const hash = v => key(v,64);
const positive = n => Number.isSafeInteger(n) && n > 0;
const month = new Intl.DateTimeFormat("en-CA", {
  timeZone:"America/Sao_Paulo", year:"numeric", month:"2-digit"
});
function period(now) {
  const parts=Object.fromEntries(month.formatToParts(now).map(p=>[p.type,p.value]));
  return parts.year+"-"+parts.month;
}
const stable = v => v === null || typeof v !== "object" ? JSON.stringify(v)
  : Array.isArray(v) ? "[" + v.map(stable).join(",") + "]"
  : "{" + Object.keys(v).sort().map(k => JSON.stringify(k)+":"+stable(v[k])).join(",") + "}";
class Rejected extends Error {}
function check(value, code="invalid") { if (!value) throw new Rejected(code); }
function exact(data, names) {
  check(data && Object.getPrototypeOf(data) === Object.prototype &&
      stable(Object.keys(data).sort()) === stable(names?names.split(" ").sort():[]));
}
async function verified(req,env) {
  check(req.method==="POST" && new URL(req.url).pathname==="/v7" &&
    req.headers.get("content-type")==="application/json" &&
    Number(req.headers.get("content-length") || 0)<=4096);
  const raw = await req.text(), sig=req.headers.get("x-tribel-signature");
  check(raw.length<=4096 && hash(env.INSTANCE) && hash(env.RUNTIME_KEY) &&
        hash(env.OPERATOR_PUBLIC) && env.RUNTIME_KEY!==env.OPERATOR_PUBLIC);
  const data=JSON.parse(raw);
  exact(data,"v installation role nonce at action tenant args");
  check(raw===stable(data) && data.v===7 && data.installation===env.INSTANCE &&
    key(data.tenant) && key(data.nonce) && positive(data.at) &&
    Math.abs(Date.now()-data.at)<=15000);
  const op=data.role==="operator";
  check((op || data.role==="runtime") && key(sig,op?128:64));
  const algorithm=op? "Ed25519" : {name:"HMAC",hash:"SHA-256"};
  const publicKey=await crypto.subtle.importKey("raw",op?decode(env.OPERATOR_PUBLIC):
    encoder.encode(env.RUNTIME_KEY),algorithm,false,["verify"]);
  check(await crypto.subtle.verify(algorithm,publicKey,decode(sig),encoder.encode(raw)));
  return data;
}
function json(value,status=200) {
  return new Response(JSON.stringify(value),{status,headers:{
    "content-type":"application/json","cache-control":"no-store"
  }});
}
export default {
  async fetch(req,env) {
    try {
      const data=await verified(req,env);
      const payload=await env.LEDGER.get(env.LEDGER.idFromName("tribel-v7")).apply(data);
      const signer=await crypto.subtle.importKey("jwk",JSON.parse(env.SIGNING_JWK),
        "Ed25519",false,["sign"]);
      const signature=hex(await crypto.subtle.sign("Ed25519",signer,encoder.encode(stable(payload))));
      return json({payload,signature});
    } catch (e) { return json({ok:false},e instanceof Rejected?403:503); }
  }
};

export class TribelLedger extends DurableObject {
  constructor(ctx,env) {
    super(ctx,env);
    this.db=ctx.storage.sql;
    this.db.exec("CREATE TABLE IF NOT EXISTS installation(id INTEGER PRIMARY KEY,value TEXT);"+
      "CREATE TABLE IF NOT EXISTS challenges(nonce TEXT PRIMARY KEY,at INTEGER);"+
      "CREATE TABLE IF NOT EXISTS owners(tenant TEXT PRIMARY KEY,rev INTEGER,channel TEXT,"+
      "epoch TEXT,policy TEXT,until_ms INTEGER,cap INTEGER,sends INTEGER,calls INTEGER,live INTEGER);"+
      "CREATE TABLE IF NOT EXISTS claims(tenant TEXT,kind TEXT,id TEXT,participant TEXT,wire TEXT,"+
      "period TEXT,amount INTEGER,reserved INTEGER,receipt TEXT,at INTEGER,"+
      "PRIMARY KEY(tenant,kind,id));"+
      "CREATE INDEX IF NOT EXISTS by_month ON claims(period,tenant,kind);"+
      "CREATE INDEX IF NOT EXISTS unresolved ON claims(tenant) WHERE receipt IS NULL;"+
      "CREATE TABLE IF NOT EXISTS adjustments(tenant TEXT,kind TEXT,id TEXT,proof TEXT,amount INTEGER,"+
      "PRIMARY KEY(tenant,kind,id));"+
      "CREATE TABLE IF NOT EXISTS reviews(tenant TEXT,kind TEXT,id TEXT,wire TEXT,proof TEXT,"+
      "amount INTEGER,signed INTEGER,PRIMARY KEY(tenant,kind,id));"+
      "CREATE TABLE IF NOT EXISTS review_log(tenant TEXT,kind TEXT,id TEXT,wire TEXT,proof TEXT,"+
      "amount INTEGER,action TEXT,at INTEGER);"+
      "CREATE TABLE IF NOT EXISTS generations(tenant TEXT,epoch TEXT,PRIMARY KEY(tenant,epoch));"+
      "CREATE TABLE IF NOT EXISTS stopped(tenant TEXT,participant TEXT,PRIMARY KEY(tenant,participant))");
  }
  row(sql,...args) { return [...this.db.exec(sql,...args)][0]; }
  apply(data) {
    const now=Date.now();
    const response={v:7,installation:this.env.INSTANCE,nonce:data.nonce,at:now,tenant:data.tenant,
      action:data.action};
    try {
      this.ctx.storage.transactionSync(()=>{
        check(data.installation===this.env.INSTANCE && Math.abs(now-data.at)<=15000,"clock");
        this.db.exec("INSERT OR IGNORE INTO installation VALUES(1,?)",this.env.INSTANCE);
        check(this.row("SELECT value FROM installation WHERE id=1").value===this.env.INSTANCE,"scope");
        this.db.exec("DELETE FROM challenges WHERE at<?",now-60000);
        check(!this.row("SELECT 1 FROM challenges WHERE nonce=?",data.nonce),"replay");
        this.db.exec("INSERT INTO challenges VALUES(?,?)",data.nonce,now);
      });
      // A rejected authorization is still a spent challenge. Commit that mark
      // separately, then atomically apply (or roll back) all business effects.
      const state=this.ctx.storage.transactionSync(()=>this.change(data,now));
      return {...response,ok:true,state};
    } catch (e) {
      if (!(e instanceof Rejected)) throw e;
      return {...response,ok:false,reason:e.message};
    }
  }
  change({tenant:t,role,action,args:a},now) {
    const db=this.db, op=role==="operator";
    const global=Number(this.env.GLOBAL_MICROBRL);
    check(positive(global) && global<=10000000000000);
    const current=this.row("SELECT * FROM owners WHERE tenant=?",t);
    const pending=this.row("SELECT id,kind,reserved,wire FROM claims WHERE tenant=? AND receipt IS NULL LIMIT 1",t);
    const rev=current?.rev||0;
    const when=period(now);
    if (action==="status") {
      exact(a,"");
      const held=this.row("SELECT COALESCE(SUM(amount),0) AS committed FROM claims WHERE tenant=? AND period=?",t,when);
      return {revision:rev,active:!!current?.live && current.until_ms>now,
        channel:current?.channel||null,epoch:current?.epoch||null,policy:current?.policy||null,
        until:current?.until_ms||0,cap:current?.cap||0,sends:current?.sends||0,calls:current?.calls||0,
        pending:pending||null,committed:held.committed};
    }
    if (action==="approve") {
      exact(a,"revision channel epoch policy until cap sends calls");
      check(op && rev===a.revision && !pending &&
        !this.row("SELECT 1 FROM reviews WHERE tenant=?",t) && key(a.channel) && key(a.epoch) && hash(a.policy)
        && current?.epoch!==a.epoch && positive(a.until) && a.until>now && a.until<=now+31*86400000
        && positive(a.cap) && a.cap<=global && positive(a.sends) && positive(a.calls)
        && a.sends<=1000000 && a.calls<=1000000,"approval");
      check(!this.row("SELECT 1 FROM generations WHERE tenant=? AND epoch=?",t,a.epoch),"retired");
      db.exec("INSERT INTO generations VALUES(?,?)",t,a.epoch);
      db.exec("INSERT OR REPLACE INTO owners VALUES(?,?,?,?,?,?,?,?,?,1)",t,rev+1,a.channel,
              a.epoch,a.policy,a.until,a.cap,a.sends,a.calls);
      return {revision:rev+1};
    }
    if (action==="retire") {
      exact(a,"epoch");
      check(key(a.epoch));
      db.exec("INSERT OR IGNORE INTO generations VALUES(?,?)",t,a.epoch);
      if(current?.epoch===a.epoch && current.live)
        db.exec("UPDATE owners SET live=0,rev=rev+1 WHERE tenant=?",t);
      return {retired:a.epoch};
    }
    if (action==="pause") {
      exact(a,"epoch");
      check(current && current.epoch===a.epoch,"epoch");
      db.exec("UPDATE owners SET live=0,rev=rev+1 WHERE tenant=?",t);
      return {revision:rev+1};
    }
    if (action==="stop") {
      exact(a,"participant");
      check(hash(a.participant));
      db.exec("INSERT OR IGNORE INTO stopped VALUES(?,?)",t,a.participant);
      return {};
    }
    if (["inspect","stage","resolve","commit"].includes(action)) {
      const write=action!=="inspect";
      exact(a,write?"id kind wire proof cost":"id kind wire");
      check(hash(a.id) && hash(a.wire) && ["model","send"].includes(a.kind));
      const item=this.row("SELECT wire,amount,reserved,receipt FROM claims WHERE tenant=? AND kind=? AND id=?",
        t,a.kind,a.id);
      check(!item || item.wire===a.wire,"mismatch");
      const decision=this.row("SELECT proof,amount FROM adjustments WHERE tenant=? AND kind=? AND id=?",
        t,a.kind,a.id);
      const review=this.row("SELECT wire,proof,amount,signed FROM reviews WHERE tenant=? AND kind=? AND id=?",
        t,a.kind,a.id);
      if (!write) return {claim:item||null,decision:decision||null,review:review||null};
      check(op===(action==="resolve") && !current?.live && !decision && hash(a.proof)
        && Number.isSafeInteger(a.cost) && a.cost>=0 && a.cost<=(item?.reserved||0)
        && (!item?.receipt || item.amount===a.cost),"review");
      const same=review && review.proof===a.proof && review.amount===a.cost && review.wire===a.wire;
      db.exec("INSERT INTO review_log VALUES(?,?,?,?,?,?,?,?)",
        t,a.kind,a.id,a.wire,a.proof,a.cost,action,now);
      if(action==="stage"){
        if(!same) db.exec("INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?,0)",
          t,a.kind,a.id,a.wire,a.proof,a.cost);
        return {proof:a.proof,amount:a.cost};
      }
      check(same,"stage");
      if(action==="resolve"){
        db.exec("UPDATE reviews SET signed=1 WHERE tenant=? AND kind=? AND id=?",t,a.kind,a.id);
        return {proof:a.proof,amount:a.cost};
      }
      check(review.signed,"approval");
      db.exec("DELETE FROM reviews WHERE tenant=? AND kind=? AND id=?",t,a.kind,a.id);
      db.exec("INSERT INTO adjustments VALUES(?,?,?,?,?)",t,a.kind,a.id,a.proof,a.cost);
      if(item && !item.receipt) db.exec("UPDATE claims SET amount=?,receipt=? WHERE tenant=? AND kind=? AND id=?",
        a.cost,a.proof,t,a.kind,a.id);
      return {proof:a.proof,amount:a.cost};
    }
    if (action==="settle") {
      exact(a,"id kind wire receipt cost");
      check(!op && !this.row("SELECT 1 FROM reviews WHERE tenant=?",t)
            && pending && pending.id===a.id &&
            pending.kind===a.kind && pending.wire===a.wire && hash(a.receipt) &&
            Number.isSafeInteger(a.cost) && a.cost>=0 && a.cost<=pending.reserved,"receipt");
      db.exec("UPDATE claims SET receipt=?,amount=? WHERE tenant=? AND kind=? AND id=?",
        a.receipt,a.cost,t,a.kind,a.id);
      return {};
    }
    check(action==="consume" && !op,"role");
    exact(a,"epoch channel policy participant id kind wire cost month");
    check(current?.live && current.until_ms>now && current.epoch===a.epoch &&
          current.channel===a.channel && current.policy===a.policy && a.month===when,"closed");
    check(hash(a.participant) && hash(a.id) && hash(a.wire) &&
          ((a.kind==="send" && a.cost===0) || (a.kind==="model" && positive(a.cost))));
    check(!pending,"pending");
    check(!this.row("SELECT 1 FROM stopped WHERE tenant=? AND participant=?",t,a.participant),"stopped");
    check(!this.row("SELECT 1 FROM claims WHERE tenant=? AND kind=? AND id=?",t,a.kind,a.id)
      && !this.row("SELECT 1 FROM adjustments WHERE tenant=? AND kind=? AND id=?",t,a.kind,a.id),"duplicate");
    const totals=this.row("SELECT COALESCE(SUM(amount),0) AS spent,"+
      "COALESCE(SUM(CASE WHEN tenant=? THEN amount ELSE 0 END),0) AS local,"+
      "COUNT(CASE WHEN tenant=? AND kind=? THEN 1 END) AS used FROM claims WHERE period=?",
      t,t,a.kind,when);
    check(totals.used<(a.kind==="send"?current.sends:current.calls) &&
      totals.local+a.cost<=current.cap && totals.spent+a.cost<=global,"budget");
    db.exec("INSERT INTO claims VALUES(?,?,?,?,?,?,?,?,NULL,?)",
      t,a.kind,a.id,a.participant,a.wire,when,a.cost,a.cost,now);
    return {id:a.id,wire:a.wire,epoch:a.epoch};
  }
}

// Ephemeral keys, local SQLite-backed workerd. No provider, no installation.
import {generateKeyPairSync,randomBytes} from "node:crypto";
import {fileURLToPath} from "node:url";
import {Miniflare,convertV4MiniflareOptions} from "miniflare";

export const nonce=()=>randomBytes(16).toString("hex");
export const stable=v=>v===null || typeof v!=="object" ? JSON.stringify(v)
 : Array.isArray(v) ? "["+v.map(stable).join(",")+"]"
 : "{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+stable(v[k])).join(",")+"}";
export const publicKey=k=>Buffer.from(k.publicKey.export({format:"jwk"}).x,"base64url").toString("hex");

export async function fixture(instance=nonce()+nonce(), limit="100000") {
  const operator=generateKeyPairSync("ed25519"),worker=generateKeyPairSync("ed25519");
  const runtime=nonce()+nonce();
  const mf=new Miniflare(convertV4MiniflareOptions({
    modules:true,scriptPath:fileURLToPath(new URL("../src/tribel.mjs",import.meta.url)),
    compatibilityDate:"2026-11-20",
    bindings:{RUNTIME_KEY:runtime,OPERATOR_PUBLIC:publicKey(operator),INSTANCE:instance,
      GLOBAL_MICROBRL:limit,SIGNING_JWK:JSON.stringify(worker.privateKey.export({format:"jwk"}))},
    durableObjects:{LEDGER:{className:"TribelLedger",useSQLite:true}}
  }));
  const local=await mf.getWorker();
  async function post(body,signature) {
    const r=await local.fetch("https://fixture.test/v7",{method:"POST",body,redirect:"manual",
      headers:{"content-type":"application/json","x-tribel-signature":signature}});
    return [r.status,await r.json()];
  }
  return {instance,worker,operator,runtime,post,close:()=>mf.dispose()};
}

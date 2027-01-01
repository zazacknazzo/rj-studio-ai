// Only for generated fixture credentials. Never accepts a URL.
import readline from "node:readline";
import {fixture,publicKey} from "./tribel-fixture.mjs";
const lines=readline.createInterface({input:process.stdin});
const lab=await fixture(process.env.TRIBEL_FIXTURE,process.env.TRIBEL_FIXTURE_LIMIT);
const seed=Buffer.from(lab.operator.privateKey.export({format:"jwk"}).d,"base64url");
const out=v=>process.stdout.write(JSON.stringify(v)+"\n");
out({runtime:lab.runtime,operator:seed.toString("hex"),public:publicKey(lab.worker)});
try {
  for await (const line of lines) {
    const {body,signature}=JSON.parse(line);
    out(await lab.post(body,signature));
  }
} finally { await lab.close(); lines.close(); }

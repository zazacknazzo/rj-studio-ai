// Bounded YCloud test extension to the existing Cloudflare authority infrastructure.
// Only hashes reach this witness. No messages, phones, API credentials or resets.
const encode = new TextEncoder();
async function valid(request, body, key) {
  if (!key || body.length > 2048) return false;
  const supplied = request.headers.get('X-Livia-Signature') || '';
  if (!/^[a-f0-9]{64}$/.test(supplied)) return false;
  const hmac = await crypto.subtle.importKey('raw', encode.encode(key),
    {name:'HMAC', hash:'SHA-256'}, false, ['verify']);
  return crypto.subtle.verify('HMAC', hmac,
    Uint8Array.from(supplied.match(/../g), x => parseInt(x, 16)), body);
}
export default {
  async fetch(request, env) {
    if (new URL(request.url).pathname === '/webhooks/ycloud' && request.method === 'POST') {
      // Stable public ingress; only this path is forwarded to the private backend.
      // Preserve bytes/signature and never forward administrative credentials.
      const target=new URL(env.INGRESS_URL);
      if (target.protocol!=='https:' || !target.hostname.endsWith('.trycloudflare.com') ||
          target.pathname!=='/webhooks/ycloud') return new Response('',{status:503});
      const reader=request.body?.getReader(), chunks=[];
      let length=0;
      if (!reader) return new Response('',{status:400});
      while (true) {
        const {done,value}=await reader.read(); if (done) break;
        length+=value.length;
        if (length>262144) { await reader.cancel(); return new Response('',{status:413}); }
        chunks.push(value);
      }
      const body=new Uint8Array(length); let offset=0;
      for (const chunk of chunks) { body.set(chunk,offset); offset+=chunk.length; }
      const forwarded=new Request(target,{method:'POST',body,redirect:'manual',
        signal:AbortSignal.timeout(5000),headers:{'Content-Type':request.headers.get('Content-Type')||'',
        'YCloud-Signature':request.headers.get('YCloud-Signature')||''}});
      try {
        const response=await (env.INGRESS_TRANSPORT ? env.INGRESS_TRANSPORT.fetch(forwarded) : fetch(forwarded));
        return new Response(null,{status:response.status});
      } catch { return new Response('',{status:503}); }
    }
    if (new URL(request.url).pathname !== '/command' || request.method !== 'POST')
      return new Response('', {status:404});
    const body = await request.arrayBuffer();
    const operator = request.headers.get('X-Livia-Role') === 'operator';
    if (!await valid(request, body, operator ? env.OPERATOR_KEY : env.RUNTIME_KEY))
      return new Response('', {status:403});
    let command;
    try { command = JSON.parse(new TextDecoder().decode(body)); }
    catch { return new Response('', {status:400}); }
    if (Math.abs(Date.now()/1000-command.time) > 60 || !/^[a-f0-9]{32}$/.test(command.nonce))
      return new Response('', {status:403});
    if (!operator && !['consume','model','status'].includes(command.action))
      return new Response('', {status:403});
    const id = env.GATE.idFromName('livia-ycloud-private-test-20261205');
    return env.GATE.get(id).fetch('https://gate/command', {
      method:'POST', body:JSON.stringify({...command, operator}),
    });
  }
};
export class YCloudGate {
  constructor(ctx, env) { this.ctx=ctx; this.env=env; }
  async fetch(request) {
    const c=await request.json();
    const now=Date.now();
    return this.ctx.storage.transaction(async tx => {
      let state=await tx.get('state') || {active:false, models:0, submissions:0, highWater:0};
      if (await tx.get('nonce:'+c.nonce)) return new Response('', {status:409});
      await tx.put('nonce:'+c.nonce, now);
      if (now < state.highWater) return new Response('', {status:409});
      state.highWater=now;
      if (c.action==='pause' && c.operator) state.active=false;
      else if (c.action==='activate' && c.operator) {
        if (now >= Number(this.env.DEADLINE_MS) || state.models >= 20)
          return new Response('', {status:409});
        state.active=true;
      } else if (['model','consume'].includes(c.action)) {
        if (!state.active || now >= Number(this.env.DEADLINE_MS) ||
            !/^[a-f0-9-]{32,64}$/.test(c.identity) || !/^[a-f0-9]{64}$/.test(c.digest))
          return new Response('', {status:409});
        // Never clear these records, including after pause/restart/activation.
        const key=c.action+':'+c.identity;
        if (await tx.get(key) || state[c.action==='model'?'models':'submissions'] >= 20)
          return new Response('', {status:409});
        await tx.put(key, {digest:c.digest, consumedAt:now});
        state[c.action==='model'?'models':'submissions']++;
      } else if (c.action!=='status') return new Response('', {status:400});
      await tx.put('state', state);
      return Response.json({...state, active:state.active && now < Number(this.env.DEADLINE_MS),
                            deadline:Number(this.env.DEADLINE_MS)});
    });
  }
}

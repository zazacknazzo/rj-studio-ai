// YCloud one-shot authority: legacy test or explicit continuous monthly policy.
// Only hashes reach this witness. No messages, phones, API credentials or resets.
const encode = new TextEncoder();
// The first key is also the legacy one-shot identity. Neither protocol can
// restart a turn owned by the other, even after a rollback or lost response.
const purposes=['generation','audit','correction','reaudit'];
function callKey(identity,purpose) {
  return 'model:'+(purpose && purpose!=='generation' ? purpose+':' : '')+identity;
}
async function valid(request, body, key, maximum=2048) {
  if (!key || body.byteLength > maximum) return false;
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
      let target, transport;
      if (env.INGRESS_MODE === 'vpc') {
        if (!env.YCLOUD_INGRESS || typeof env.YCLOUD_INGRESS.fetch !== 'function')
          return new Response('', {status:503});
        target = new URL('http://127.0.0.1:8002/webhooks/ycloud');
        transport = env.YCLOUD_INGRESS;
      } else {
        if (env.INGRESS_MODE && env.INGRESS_MODE !== 'quick')
          return new Response('', {status:503});
        try { target = new URL(env.INGRESS_URL); }
        catch { return new Response('', {status:503}); }
        if (target.protocol!=='https:' || !target.hostname.endsWith('.trycloudflare.com') ||
            target.pathname!=='/webhooks/ycloud') return new Response('',{status:503});
        transport = env.INGRESS_TRANSPORT;
      }
      const reader=request.body?.getReader(), chunks=[];
      let length=0;
      if (!reader) return new Response('',{status:400});
      while (true) {
        const {done,value}=await reader.read(); if (done) break;
        length+=value.length;
        if (length>262144) {
          reader.cancel().catch(()=>{});
          return new Response('',{status:413});
        }
        chunks.push(value);
      }
      const body=new Uint8Array(length); let offset=0;
      for (const chunk of chunks) { body.set(chunk,offset); offset+=chunk.length; }
      const forwarded=new Request(target,{method:'POST',body,redirect:'manual',
        signal:AbortSignal.timeout(5000),headers:{'Content-Type':request.headers.get('Content-Type')||'',
        'YCloud-Signature':request.headers.get('YCloud-Signature')||''}});
      try {
        const response=await (transport ? transport.fetch(forwarded) : fetch(forwarded));
        return new Response(null,{status:response.status});
      } catch { return new Response('',{status:503}); }
    }
    if (new URL(request.url).pathname !== '/command' || request.method !== 'POST')
      return new Response('', {status:404});
    const body = await request.arrayBuffer();
    const operator = request.headers.get('X-Livia-Role') === 'operator';
    if (!await valid(request, body, operator ? env.OPERATOR_KEY : env.RUNTIME_KEY,operator?16384:2048))
      return new Response('', {status:403});
    let command;
    try { command = JSON.parse(new TextDecoder().decode(body)); }
    catch { return new Response('', {status:400}); }
    if (!Number.isInteger(command.time) || Math.abs(Date.now()/1000-command.time) > 60 ||
        !/^[a-f0-9]{32}$/.test(command.nonce))
      return new Response('', {status:403});
    if (!operator && !['consume','model','settle_model','transcribe','status'].includes(command.action))
      return new Response('', {status:403});
    // A dedicated deployment has a private namespace and one immutable scope.
    // No command (including configure) chooses another object or resets a cycle.
    const isolated = env.INGRESS_MODE === 'authority';
    if (isolated && (!/^[a-f0-9]{32}$/.test(env.INSTALLATION_ID) ||
        !/^[a-f0-9]{64}$/.test(env.INSTALLATION_SCOPE) || !env.COMPANY_BRL))
      return new Response('',{status:503});
    const id = env.GATE.idFromName(isolated ? 'installation:'+env.INSTALLATION_ID :
      'livia-ycloud-private-test-20261205');
    return env.GATE.get(id).fetch('https://gate/command', {
      method:'POST', body:JSON.stringify({...command, operator}),
    });
  }
};
export class YCloudGate {
  constructor(ctx, env) { this.ctx=ctx; this.env=env; this.now=()=>Date.now(); }
  async fetch(request) {
    const c=await request.json();
    const now=this.now();
    const next=c.next_audience;
    let digest;
    if (c.action==='transition' && next && Array.isArray(next.roster)) {
      const fields=['audience-v1',this.env.INSTALLATION_SCOPE,next.channel,next.epoch,next.mode,...next.roster];
      const hash=await crypto.subtle.digest('SHA-256',encode.encode(fields.join(':')));
      digest=Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
    }
    return this.ctx.storage.transaction(async tx => {
      let state=await tx.get('state') || {active:false, models:0, submissions:0, highWater:0};
      state.revision ??= 0;
      state.revoked ??= false;
      if (await tx.get('nonce:'+c.nonce)) return new Response('', {status:409});
      await tx.put('nonce:'+c.nonce, now);
      if (now < state.highWater) return new Response('', {status:409});
      state.highWater=now;
      // Optional deployment ceiling can only narrow the signed ADR 0027 policy.
      const cap=this.env.COMPANY_BRL;
      const ceiling=cap===undefined ? 50000000 :
        (/^([1-9]|[1-4][0-9]|50)$/.test(cap) ? Number(cap)*1000000 : 0);
      const month=budgetPeriod(now);
      let luna=state.policy?.monthly_budget?.profile==='openai-luna-20261221-brl50-v1';
      let usageProfile=luna?'openai-luna-20261221-confirmed-v1':'openai-sol-20261202-confirmed-v1';
      let budget=await tx.get('month:'+month) || {models:0,submissions:0,reserved_microbrl:0};
      const isolated=this.env.INGRESS_MODE==='authority';
      let pilotGrant;
      const stopping=c.operator && ['pause','emergency'].includes(c.action);
      const previous=state.audience_revision;
      // Binding installed only on the existing, paused authority. Its absence
      // after first use must never make legacy activation possible again.
      const owner=this.env.OWNER_PARTICIPANT;
      const privateRoute=isolated && typeof owner==='string' && /^[a-f0-9]{64}$/.test(owner)
        && luna && pinnedOwner(state,owner);
      if (state.owner_session && now>=state.owner_session.until_ms && state.active) {
        state.active=false;
        state.revision++;
      }
      const pinned=state.policy && state.policy.scope===this.env.INSTALLATION_SCOPE &&
        state.limit_microbrl===ceiling && ceiling>0 && ceiling<=30000000;
      if (c.action==='migrate_luna') {
        if (!isolated || !c.operator || !pinned || state.active || state.revoked || !state.service ||
            state.price_review || state.audience_authorization || state.audio_authorization ||
            state.audience_revision || state.pilot_roster || this.env.PILOT_ROSTER!==undefined ||
            state.policy.monthly_budget.profile!=='openai-sol-20261202-brl50-v1' ||
            c.expected_revision!==state.revision || c.policy_id!==state.policy.id ||
            c.models!==state.models || c.submissions!==state.submissions || c.period!==month ||
            c.reserved!==budget.reserved_microbrl || c.limit!==ceiling || now>=state.policy.monthly_budget.valid_until || now<state.policy.approved_at || !validPolicy(state.policy,state.policy.approved_at))
          return new Response('',{status:409});
        state.policy.monthly_budget.profile='openai-luna-20261221-brl50-v1';
        state.revision++;
        luna=true;
        usageProfile='openai-luna-20261221-confirmed-v1';
        c.action='status';
      }
      if (c.action==='review_prices') {
        const review={sha256:luna?'a5c4cb3bfc5915b2f374893e2c657441f92c4c3ebfbbe2c46893a9da785a4305':'12badd689a4519c902070d5af095ee1c7fc1ba41e383838557c395c6b688151b',valid_until:Date.UTC(2027,0,21)};
        if (!isolated || !c.operator || !pinned || state.active || state.revoked || !state.service ||
            state.price_review || c.policy_id!==state.policy.id || c.expected_revision!==state.revision ||
            c.period!==month || c.service_total!==budget.submissions+
              (state.service.period===month ? state.service.used : 0) ||
            c.service_total>=1000 || now<Date.UTC(2026,11,21) || now>=review.valid_until ||
            canonical(c.review)!==canonical(review)) return new Response('',{status:409});
        state.price_review=review;
        state.revision++;
        c.action='status';
      }
      if (c.action==='transition') {
        if (!isolated || !c.operator || !pinned || state.revoked || state.active || !state.service ||
            this.env.PILOT_ROSTER!==undefined || (!previous && state.pilot_roster) ||
            c.expected_revision!==state.revision || c.policy_id!==state.policy.id ||
            c.previous!==(previous?.digest ?? state.policy.scope) ||
            !digest || digest!==next.digest || next.epoch!==(previous?.epoch ?? 0)+1 ||
            !/^[a-f0-9]{64}$/.test(next.channel) || (previous && next.channel!==previous.channel) ||
            !['list','inbound'].includes(next.mode) || !next.roster.length || next.roster.length>10 ||
            (next.mode==='inbound' && next.roster.length!==1) ||
            !next.roster.every((v,i)=>typeof v==='string' && /^[a-f0-9]{64}$/.test(v) &&
              (!i || v>next.roster[i-1]))) return new Response('',{status:409});
        if (owner!==undefined && (!privateRoute || (previous?.mode==='inbound' && previous.roster[0]!==owner) || next.mode!=='list' ||
            next.roster.length!==1 || next.roster[0]!==owner)) return new Response('',{status:409});
        if (owner===undefined && state.owner_session) {
          delete state.owner_session;
          delete state.owner_usage;
          delete state.owner_participant;
        }
        state.audience_revision=next;
        state.pilot_roster=next.roster;
        state.revision++;
        c.action='status';
      }
      const revision=state.audience_revision;
      if (['activate','model','consume','manual'].includes(c.action) &&
          c.audience_scope!==revision?.digest) return new Response('',{status:409});
      // A guest is scoped to a single operator-approved window. It never
      // changes the roster, the financial owner or manual reply permissions.
      const guest=this.env.GUEST_PARTICIPANT;
      const guestEnd=Number(this.env.GUEST_UNTIL_MS);
      const guestPinned=privateRoute && typeof guest==='string' && /^[a-f0-9]{64}$/.test(guest)
        && guest!==owner && Number.isSafeInteger(guestEnd) && now<guestEnd;
      const guestTurn=guestPinned && state.owner_session?.guest===guest &&
        state.owner_session.until_ms<=guestEnd && c.participant===guest &&
        ['model','consume'].includes(c.action);
      if (!stopping && (this.env.PILOT_ROSTER!==undefined || state.pilot_roster || c.participant!==undefined)) {
        let people;
        try { people=revision ? revision.roster : JSON.parse(this.env.PILOT_ROSTER); }
        catch { return new Response('',{status:409}); }
        if (!isolated || !Array.isArray(people) || people.length<1 || people.length>10 ||
            !people.every(p=>typeof p==='string' && /^[a-f0-9]{64}$/.test(p)) ||
            new Set(people).size!==people.length ||
            (state.policy && JSON.stringify(state.pilot_roster)!==JSON.stringify(people.sort())))
          return new Response('',{status:409});
        state.pilot_roster=people.sort();
        if (['model','consume','manual'].includes(c.action)) {
          if ((revision?.mode==='inbound' ? !/^[a-f0-9]{64}$/.test(c.participant) : !people.includes(c.participant) && !guestTurn) ||
              c.scope!==this.env.INSTALLATION_SCOPE ||
              (c.action==='consume' && (await tx.get('model:'+c.identity))?.audience_scope!==revision?.digest) ||
              (c.action==='consume' &&
                (await tx.get('model:'+c.identity))?.participant!==c.participant))
            return new Response('',{status:409});
          pilotGrant={action:c.action,scope:c.scope,participant:c.participant,
            identity:c.identity,digest:c.digest};
        }
      }
      if (isolated) {
        const scope=this.env.INSTALLATION_SCOPE;
        if (!ceiling || (state.policy && state.policy.scope!==scope) ||
            (state.limit_microbrl!==undefined && state.limit_microbrl!==ceiling) ||
            ['authorize_audio','authorize_audience','transcribe'].includes(c.action) ||
            (c.action==='configure' && (c.policy?.scope!==scope || c.carry?.microbrl!==0 ||
              c.policy?.prior_reservations?.calls!==0)) ||
            (['activate','model','consume','manual'].includes(c.action) && !state.policy))
          return new Response('',{status:409});
        state.limit_microbrl=ceiling;
        // The provider allowance belongs to the number, even across installations.
        // Register the verified prior usage once, separately from new AI reservations.
        if (c.action==='bind_service_allowance' && c.operator) {
          if (!state.policy || state.active || state.revoked || state.service ||
              c.expected_revision!==state.revision || c.policy_id!==state.policy.id ||
              c.period!==month || !Number.isSafeInteger(c.used) || c.used<0 || c.used>1000)
            return new Response('',{status:409});
          state.service={period:month,used:c.used};
          state.revision++;
          c.action='status';
        }
        if (['activate','model','consume','manual'].includes(c.action) && (!state.service ||
            budget.submissions+(state.service.period===month ? state.service.used : 0)>=1000))
          return new Response('',{status:409});
      }
      const session=state.owner_session;
      const restricted=owner!==undefined || session!==undefined;
      const usage=state.owner_usage;
      if ((c.owner_session!==undefined && (c.action!=='activate' || !privateRoute)) ||
          (c.session_id!==undefined && !session)) return new Response('',{status:409});
      if (restricted && ['activate','model','consume','manual'].includes(c.action)) {
        if (!privateRoute || !pinned || revision?.mode!=='list' || revision.roster.length!==1 ||
            revision.roster[0]!==owner || !pilotGrant && c.action!=='activate' ||
            (c.action==='manual' && session?.operator_replies!==true) ||
            state.audio_authorization || state.audience_authorization)
          return new Response('',{status:409});
        if (c.action!=='activate') {
          if (!session || !usage || !state.active || c.session_id!==session.id ||
              now>=session.until_ms || (c.participant!==owner && !guestTurn) ||
              usage.submissions>=session.max_submissions ||
              (c.action==='model' && (stageMissing(c) || usage.calls>=session.max_calls ||
                usage.microbrl+c.amount_microbrl>session.max_microbrl)))
            return new Response('',{status:409});
          if (c.action==='consume') {
            const original=await tx.get('model:'+c.identity);
            if (original?.purpose!=='generation' || original.revision!==state.revision ||
                original.owner_session_id!==session.id) return new Response('',{status:409});
          }
        }
      }
      let usageSettlement;
      const correction=c.attempt===2;
      const stage=purposes.indexOf(c.purpose);
      if (c.purpose!==undefined && (stage<0 || !isolated || !luna || c.attempt!==undefined ||
          !['model','settle_model'].includes(c.action) || typeof c.identity!=='string' ||
          !/^[a-f0-9]{64}$/.test(c.identity))) return new Response('',{status:409});
      if (c.attempt!==undefined && (!correction || !isolated || !luna ||
          !['model','settle_model'].includes(c.action) || !/^[a-f0-9]{64}$/.test(c.identity)))
        return new Response('',{status:409});
      const modelKey=correction?'model:2:'+c.identity:callKey(c.identity,c.purpose);
      if (['pause','emergency'].includes(c.action) && c.operator) {
        state.active=false; state.revision++;
        if (c.action==='emergency') state.revoked=true;
      } else if (c.action==='configure' && c.operator) {
        if (state.active || state.revoked || c.expected_revision!==state.revision ||
            !validPolicy(c.policy,now)) return new Response('',{status:409});
        if (state.policy) {
          if (!/^[a-f0-9]{64}$/.test(c.identity)) return new Response('',{status:409});
          if (canonical(state.policy)!==canonical(c.policy)) return new Response('',{status:409});
        } else {
          const carry=c.carry;
          if (!carry || carry.models!==state.models || carry.submissions!==state.submissions ||
              !Number.isSafeInteger(carry.microbrl) || carry.microbrl<0 || carry.microbrl>50000000 ||
              (state.models>0 && carry.microbrl===0) || !Array.isArray(c.retired) ||
              carry.microbrl<c.policy.prior_reservations.microusd*12 ||
              (state.models>0 && carry.microbrl===c.policy.prior_reservations.microusd*12) ||
              c.retired.length!==state.submissions || c.retired.length>20)
            return new Response('',{status:409});
          const identities=new Set(), submissions=new Set();
          for (const intent of c.retired) {
            if (!/^[a-f0-9]{64}$/.test(intent.identity) ||
                !/^[a-f0-9-]{32,64}$/.test(intent.submission_key) ||
                identities.has(intent.identity) || submissions.has(intent.submission_key) ||
                !await tx.get('model:'+intent.identity) ||
                !await tx.get('consume:'+intent.submission_key)) return new Response('',{status:409});
            identities.add(intent.identity); submissions.add(intent.submission_key);
          }
          for (const intent of c.retired) {
            await tx.put('consume:'+intent.identity,await tx.get('consume:'+intent.submission_key));
          }
          budget={models:state.models,submissions:state.submissions,reserved_microbrl:carry.microbrl};
          state.policy=c.policy; state.revision++;
        }
      }
      else if (c.action==='authorize_audience' && c.operator) {
        if (state.active || state.revoked || !state.policy ||
            c.expected_revision!==state.revision || !validAudience(c.authorization,state.policy,now))
          return new Response('',{status:409});
        if (state.audience_authorization && canonical(state.audience_authorization)!==canonical(c.authorization))
          return new Response('',{status:409});
        if (!state.audience_authorization) {
          state.audience_authorization=c.authorization; state.revision++;
        }
      }
      else if (c.action==='authorize_audio' && c.operator) {
        if (state.active || state.revoked || c.expected_revision!==state.revision ||
            !validAudio(c.authorization,state.policy,state.audience_authorization,now))
          return new Response('',{status:409});
        if (state.audio_authorization && canonical(state.audio_authorization)!==canonical(c.authorization))
          return new Response('',{status:409});
        if (!state.audio_authorization) { state.audio_authorization=c.authorization; state.revision++; }
      }
      else if (c.action==='activate' && c.operator) {
        if (state.audio_authorization && c.audio_authorization_id!==state.audio_authorization.id)
          return new Response('',{status:409});
        if (state.audience_authorization && c.audience_authorization_id!==state.audience_authorization.id)
          return new Response('',{status:409});
        if (state.revoked || (state.policy
          ? now>=(state.price_review?.valid_until ?? state.policy.monthly_budget.valid_until) || c.policy_id!==state.policy.id ||
            budget.reserved_microbrl>=ceiling || budget.models>=1000 || budget.submissions>=1000
          : now >= Number(this.env.DEADLINE_MS) || state.models >= 20))
          return new Response('', {status:409});
        if (restricted) {
          const spec=c.owner_session;
          if (state.active || c.expected_revision!==state.revision ||
              (spec?.guest!==undefined && (!guestPinned || spec.guest!==guest ||
                spec.until_ms>guestEnd || spec.operator_replies!==undefined)) ||
              !validOwnerSession(spec,now,state.price_review?.valid_until ??
                state.policy.monthly_budget.valid_until) || await tx.get('owner:'+spec.id))
            return new Response('',{status:409});
          await tx.put('owner:'+spec.id,{opened:now,revision:state.revision+1});
          state.owner_session=spec;
          state.owner_participant=owner;
          state.owner_usage={calls:0,submissions:0,microbrl:0};
        }
        state.active=true; state.revision++;
      } else if (c.action==='settle_model') {
        // Financial settlement is allowed while paused/revoked/expired. It never
        // changes activation, policy, model counters or one-shot tombstones.
        if (!/^[a-f0-9-]{32,64}$/.test(c.identity)) return new Response('',{status:409});
        const item=await tx.get(modelKey);
        const isLuna=item?.tariff==='luna';
        const actual=item && confirmedCost(c.usage,item,isLuna);
        if (!state.policy || c.policy_id!==state.policy.id || !item ||
            item.purpose!==c.purpose || !item.reservation || item.digest!==c.digest || item.policy_id!==c.policy_id ||
            c.profile!==(isLuna?usageProfile:"openai-sol-20261202-confirmed-v1") || actual===null ||
            actual>item.reservation.amount_microbrl)
          return new Response('',{status:409});
        usageSettlement={identity:c.identity,...(stage>=0?{purpose:c.purpose}:{}),
          ...(correction?{attempt:2}:{}),digest:item.digest,profile:c.profile,period:item.period,
          actual_microbrl:actual,released_microbrl:item.reservation.amount_microbrl-actual};
        if (item.usage) {
          if (canonical(item.usage)!==canonical(c.usage)) return new Response('',{status:409});
        } else {
          let original=item.period===month ? budget : await tx.get('month:'+item.period);
          if (!original || original.reserved_microbrl<usageSettlement.released_microbrl)
            return new Response('',{status:409});
          original.reserved_microbrl-=usageSettlement.released_microbrl;
          original.released_microbrl=(original.released_microbrl||0)+usageSettlement.released_microbrl;
          original.confirmed_estimated_microbrl=(original.confirmed_estimated_microbrl||0)+actual;
          if (item.period===month) budget=original;
          else await tx.put('month:'+item.period,original);
          await tx.put(modelKey,{...item,usage:c.usage});
        }
      } else if (c.action==='manual') {
        // A separate operator-signed one-shot grant. Never create a model reservation
        // or a consume key. Share the verified number allowance with all sends.
        if (!isolated || !c.operator || !state.active || state.revoked ||
            state.audience_authorization || state.audio_authorization ||
            c.scope!==state.policy.scope || c.policy_id!==state.policy.id ||
            c.expected_revision!==state.revision || c.expected_submissions!==state.submissions ||
            now>=(state.price_review?.valid_until ?? state.policy.monthly_budget.valid_until) || budget.reserved_microbrl>=ceiling ||
            ![c.identity,c.digest,c.actor].every(v=>typeof v==='string' && /^[a-f0-9]{64}$/.test(v)) ||
            await tx.get('manual:'+c.identity)) return new Response('',{status:409});
        await tx.put('manual:'+c.identity,{digest:c.digest,actor:c.actor,consumedAt:now,
          ...(pilotGrant||{}),...(session ? {owner_session_id:session.id} : {})});
        if (session) usage.submissions++;
        state.submissions++;
        budget.submissions++;
      } else if (['model','consume','transcribe'].includes(c.action)) {
        if (state.audio_authorization && c.audio_authorization_id!==state.audio_authorization.id)
          return new Response('',{status:409});
        if (state.audience_authorization && c.audience_authorization_id!==state.audience_authorization.id)
          return new Response('',{status:409});
        if (!state.active || state.revoked ||
            (state.policy ? c.policy_id!==state.policy.id || now>=(state.price_review?.valid_until ?? state.policy.monthly_budget.valid_until)
                          : now>=Number(this.env.DEADLINE_MS) || c.policy_id) ||
            !/^[a-f0-9-]{32,64}$/.test(c.identity) || !/^[a-f0-9]{64}$/.test(c.digest))
          return new Response('', {status:409});
        // Never clear these records, including after pause/restart/activation.
        if (correction || stage>0) {
          const priorPurpose=purposes[stage-1]; // undefined for a legacy attempt
          const prior=await tx.get(callKey(c.identity,priorPurpose));
          if (!prior?.usage || prior.purpose!==priorPurpose || prior.tariff!=='luna' ||
              prior.policy_id!==c.policy_id || prior.revision!==state.revision ||
              prior.participant!==c.participant || prior.audience_scope!==revision?.digest ||
              await tx.get('consume:'+c.identity)) return new Response('',{status:409});
        }
        if (stage===0 && await tx.get('consume:'+c.identity)) return new Response('',{status:409});
        if (c.action==='consume' && (await tx.get(callKey(c.identity)))?.purpose==='generation') {
          // This is only a financial prerequisite. The caller must independently
          // authorize the final text and delivery. A started correction voids the
          // two-call path even when the correction never returns a usage receipt.
          const corrected=await tx.get(callKey(c.identity,'correction'));
          const last=await tx.get(callKey(c.identity,corrected?'reaudit':'audit'));
          if (!last?.usage || last.revision!==state.revision || last.policy_id!==c.policy_id ||
              last.participant!==c.participant || last.audience_scope!==revision?.digest)
            return new Response('',{status:409});
        }
        const key=c.action==='model'?modelKey:c.action+':'+c.identity;
        const counter=c.action==='consume'?'submissions':'models';
        if (await tx.get(key) || (state.policy ? budget[counter]>=1000 : state[counter]>=20))
          return new Response('', {status:409});
        if (state.policy) {
          if (c.action==='transcribe') {
            if (!state.audio_authorization || now>=state.audio_authorization.valid_until ||
                !/^[a-f0-9]{64}$/.test(c.identity) || c.model!=='gpt-transcribe' ||
                !/^[a-f0-9]{64}$/.test(c.media_sha256) ||
                !Number.isSafeInteger(c.duration_ms) || c.duration_ms<1 || c.duration_ms>180000 ||
                !Number.isSafeInteger(c.media_bytes) || c.media_bytes<1 || c.media_bytes>16777216 ||
                c.amount_microbrl!==162000 || budget.reserved_microbrl+162000>ceiling)
              return new Response('',{status:409});
            budget.reserved_microbrl+=162000;
            budget.transcriptions=(budget.transcriptions||0)+1;
            state.transcriptions=(state.transcriptions||0)+1;
          } else if (c.action==='model') {
            if (!Number.isInteger(c.input_tokens) || c.input_tokens<0 || c.input_tokens>128000 ||
                !Number.isInteger(c.output_tokens) || c.output_tokens<1 || c.output_tokens>8192)
              return new Response('',{status:409});
            const amount=(luna ? Math.ceil((c.input_tokens+c.output_tokens*2)/4)
                               : c.input_tokens*5+c.output_tokens*10)*12;
            if (c.amount_microbrl!==amount || budget.reserved_microbrl+amount>ceiling)
              return new Response('',{status:409});
            budget.reserved_microbrl+=amount;
          } else if (!/^[a-f0-9]{64}$/.test(c.identity) || !await tx.get('model:'+c.identity)) {
            return new Response('',{status:409});
          }
          budget[counter]++;
        } else if (c.action==='transcribe') return new Response('',{status:409});
        if (session) {
          if (c.action==='model') {
            usage.calls++;
            usage.microbrl+=c.amount_microbrl;
          } else usage.submissions++;
        }
        await tx.put(key, {digest:c.digest, consumedAt:now,...(pilotGrant||{}),
          ...(session ? {owner_session_id:session.id} : {}),
          ...(revision ? {audience_scope:revision.digest} : {}),
          ...(stage>=0 ? {purpose:c.purpose} : {}),
          ...(state.policy && c.action==='model' ? {policy_id:c.policy_id,period:month,
            ...(luna?{tariff:"luna",revision:state.revision}:{}),reservation:{input_tokens:c.input_tokens,output_tokens:c.output_tokens,
                         amount_microbrl:c.amount_microbrl}} : {})});
        state[counter]++;
      } else if (c.action!=='status') return new Response('', {status:400});
      if (state.policy) await tx.put('month:'+month,budget);
      await tx.put('state', state);
      return Response.json({...state,
        ...(guestPinned ? {guest_version:1,guest_participant:guest,guest_until_ms:guestEnd} : {}),
        ...(privateRoute ? {owner_version:1,owner_replies_version:1} : {}),
        ...(isolated ? {manual_version:1} : {}),
        ...(isolated && luna ? {purpose_version:1} : {}),
        ...(pilotGrant ? {pilot_grant:pilotGrant} : {}),
        usage_settlement_profile:usageProfile,
        ...(stage>=0 && c.action==='model' ?
            {model_grant:{identity:c.identity,digest:c.digest,purpose:c.purpose}} : {}),
        ...(correction && c.action==='model' ?
            {correction_grant:{identity:c.identity,digest:c.digest,attempt:2}} : {}),
        ...(usageSettlement ? {usage_settlement:usageSettlement} : {}),
        active:state.active && !state.revoked && (!restricted || (privateRoute && !!state.owner_session)) && (state.policy
          ? now<(state.price_review?.valid_until ?? state.policy.monthly_budget.valid_until) : now<Number(this.env.DEADLINE_MS)),
        deadline:state.policy ? null : Number(this.env.DEADLINE_MS),
        monthly_ai_budget:state.policy ? {...budget,
          gross_reserved_microbrl:budget.reserved_microbrl+(budget.released_microbrl||0),
          period:month,limit_microbrl:ceiling} : null});
    });
  }
}

export function budgetPeriod(at) {
  const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit'})
    .formatToParts(new Date(at));
  return parts.find(p=>p.type==='year').value+'-'+parts.find(p=>p.type==='month').value;
}
function canonical(value) {
  if (value===null || typeof value!=='object') return JSON.stringify(value);
  return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
}
function confirmedCost(usage,item,luna) {
  const keys=['input_tokens','output_tokens','total_tokens','cached_input_tokens',
              'cache_write_tokens','reasoning_tokens'];
  if (!usage || !item.reservation || Object.keys(usage).sort().join(',')!==keys.sort().join(',') ||
      !keys.every(k=>Number.isSafeInteger(usage[k]) && usage[k]>=0) ||
      usage.input_tokens>item.reservation.input_tokens || usage.output_tokens>item.reservation.output_tokens ||
      usage.total_tokens!==usage.input_tokens+usage.output_tokens ||
      usage.cached_input_tokens+usage.cache_write_tokens>usage.input_tokens ||
      usage.reasoning_tokens>usage.output_tokens) return null;
  const uncached=usage.input_tokens-usage.cached_input_tokens-usage.cache_write_tokens;
  if (luna) return Math.ceil((uncached*100+usage.cached_input_tokens*10+
                              usage.cache_write_tokens*125+usage.output_tokens*500)/1000)*12;
  return Math.ceil((uncached*20+usage.cached_input_tokens+usage.cache_write_tokens*50+
                    usage.output_tokens*100)/10)*12;
}
function validPolicy(p,now) {
  if (!p || !/^[a-f0-9]{32}$/.test(p.id) || !/^[a-f0-9]{64}$/.test(p.scope) ||
      !Number.isSafeInteger(p.approved_at) || Math.abs(now-p.approved_at)>60000 ||
      budgetPeriod(now)!==budgetPeriod(p.approved_at)) return false;
  const prior=p.prior_reservations;
  if (!prior || Object.keys(prior).sort().join(',')!=='calls,microusd,source_sha256,tokens' ||
      !['calls','tokens','microusd'].every(k=>Number.isSafeInteger(prior[k]) && prior[k]>=0) ||
      !/^[a-f0-9]{64}$/.test(prior.source_sha256) ||
      Boolean(prior.calls)!==Boolean(prior.tokens) || Boolean(prior.calls)!==Boolean(prior.microusd) ||
      Boolean(prior.calls)!==(prior.source_sha256!=='0'.repeat(64))) return false;
  const expected={version:1,id:p.id,scope:p.scope,operation_mode:'continuous',audience:'allowlist',
    approved_at:p.approved_at,joint_rollback_accepted:true,monthly_model_cap:1000,monthly_submission_cap:1000,
    prior_reservations:prior,monthly_budget:{version:1,profile:p.monthly_budget?.profile==='openai-luna-20261221-brl50-v1'
        ? 'openai-luna-20261221-brl50-v1' : 'openai-sol-20261202-brl50-v1',limit_microbrl:50000000,
                    configured_at:p.approved_at,valid_until:Date.UTC(2027,0,2)}};
  return p.approved_at>=Date.UTC(2026,11,2) && now<Date.UTC(2027,0,2) && canonical(p)===canonical(expected);
}

function validAudience(a,p,now) {
  if (!a || !/^[a-f0-9]{32}$/.test(a.id) || !/^[a-f0-9]{64}$/.test(a.approval_sha256) ||
      !Number.isSafeInteger(a.approved_at) || Math.abs(now-a.approved_at)>60000 ||
      a.approved_at<p.approved_at || now>=p.monthly_budget.valid_until) return false;
  return canonical(a)===canonical({version:1,id:a.id,policy_id:p.id,scope:p.scope,
    audience:'customer_initiated',approved_at:a.approved_at,approval_sha256:a.approval_sha256});
}

function validAudio(a,p,audience,now) {
  if (!p || !audience || !a || !/^[a-f0-9]{32}$/.test(a.id) ||
      !/^[a-f0-9]{64}$/.test(a.approval_sha256) || !Number.isSafeInteger(a.approved_at) ||
      Math.abs(now-a.approved_at)>60000 || a.approved_at<p.approved_at || now>=p.monthly_budget.valid_until)
    return false;
  return canonical(a)===canonical({version:1,id:a.id,policy_id:p.id,scope:p.scope,
    audience_authorization_id:audience.id,approved_at:a.approved_at,approval_sha256:a.approval_sha256,
    model:'gpt-transcribe',maximum_seconds:180,maximum_bytes:16777216,
    reservation_microusd:13500,reservation_microbrl:162000,valid_until:p.monthly_budget.valid_until});
}

function pinnedOwner(state,owner) {
  return !state.owner_session || state.owner_participant===owner;
}

function stageMissing(command) {
  return !purposes.includes(command.purpose) || command.attempt!==undefined;
}

function validOwnerSession(spec,now,end) {
  return !!spec && Object.keys(spec).sort().join(',')===
      (spec.guest!==undefined ? 'guest,id,max_calls,max_microbrl,max_submissions,until_ms' :
       spec.operator_replies===true
        ? 'id,max_calls,max_microbrl,max_submissions,operator_replies,until_ms'
        : 'id,max_calls,max_microbrl,max_submissions,until_ms') &&
    typeof spec.id==='string' && /^[a-f0-9]{32}$/.test(spec.id) &&
    [spec.until_ms,spec.max_calls,spec.max_submissions,spec.max_microbrl]
      .every(n=>Number.isSafeInteger(n) && n>0) &&
    spec.until_ms>now && spec.until_ms<=Math.min(end,now+7200000) &&
    budgetPeriod(spec.until_ms-1)===budgetPeriod(now) &&
    spec.max_calls<=100 && spec.max_submissions<=50 && spec.max_microbrl<=10444800;
}

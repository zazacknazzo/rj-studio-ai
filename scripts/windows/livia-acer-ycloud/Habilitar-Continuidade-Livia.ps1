[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$continuityMode = if ($Apply) { 'apply' } else { 'preview' }
$probe = @'
import json,pathlib,sys,httpx
cfg=json.loads(pathlib.Path('/home/livia/.local/share/rj-studio/private/runtime.json').read_text())
with httpx.Client(trust_env=False,timeout=15) as client:
    headers={'Authorization':'Bearer '+cfg['waha_operator_token']}
    base='http://127.0.0.1:8002'
    response=client.get(base+'/ready',headers=headers)
    response.raise_for_status()
    ready=response.json()
    if sys.argv[1]=='apply':
        if (not ready.get('egress') or not ready.get('runtime_ready')
                or ready.get('uncertain_deliveries') or ready.get('unresolved_model_call')):
            raise SystemExit('Atendimento precisa estar ativo e verificado antes de habilitar continuidade.')
        response=client.post(base+'/ops/continuity',headers=headers,json={
            'confirmed_scope':ready['scope'],'control_revision':ready['control_revision'],
            'enabled':True,'automatic_recovery_authorized':True})
        response.raise_for_status()
        ready=response.json()
    print(json.dumps({'mode':sys.argv[1],'continuity':ready.get('continuity'),
                      'active':ready.get('egress'),'runtime_ready':ready.get('runtime_ready')},ensure_ascii=False))
'@
$probe | & wsl.exe -d Livia-Acer -u livia --cd / --exec /home/livia/rj-studio-ai/.venv/bin/python - $continuityMode
if ($LASTEXITCODE -ne 0) { throw 'Continuidade não habilitada. Estado comercial preservado.' }

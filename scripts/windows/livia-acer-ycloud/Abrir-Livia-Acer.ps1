$ErrorActionPreference = 'Stop'
$probe = @'
import json,pathlib,time,httpx
root=pathlib.Path('/home/livia/.local/share/rj-studio')
config=json.loads((root/'private/runtime.json').read_text())
with httpx.Client(trust_env=False,timeout=3) as c:
    for _ in range(45):
        try:
            r=c.post('http://127.0.0.1:8765/local/open',headers={'Authorization':'Bearer '+config['waha_operator_token']})
            r.raise_for_status()
            print('http://127.0.0.1:8765/#login='+r.json()['code'])
            break
        except httpx.HTTPError:time.sleep(1)
    else:raise SystemExit('console_unavailable')
'@
# A foreground WSL client keeps the owned distribution alive while systemd
# supervises the services. flock prevents duplicate keepalive processes.
Start-Process -FilePath 'wsl.exe' -ArgumentList @(
    '-d', 'Livia-Acer', '-u', 'livia', '--exec',
    'flock', '-n', '/home/livia/.local/share/rj-studio/private/wsl-keepalive.lock',
    'sleep', 'infinity'
) -WindowStyle Hidden
$consoleUrl = @(& wsl.exe -d Livia-Acer -u livia --exec /home/livia/rj-studio-ai/.venv/bin/python -c $probe)
if ($LASTEXITCODE -ne 0 -or $consoleUrl.Count -ne 1 -or
    $consoleUrl[0] -notmatch '^http://127\.0\.0\.1:8765/#login=[A-Za-z0-9_-]{32,100}$') {
    throw 'O painel nao respondeu. Os registros privados permanecem no Linux.'
}
Start-Process -FilePath $consoleUrl[0].Trim()


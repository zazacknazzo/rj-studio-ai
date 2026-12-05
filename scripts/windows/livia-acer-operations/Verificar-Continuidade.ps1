param(
    [ValidateSet('reference','verify')][string]$Action = 'verify',
    [switch]$LibraryOnly
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2.0

function Get-LiviaContinuityDecision {
    param([bool]$BootChanged, [bool]$Preserved, [bool]$Connected, [bool]$Active, [bool]$Budget)
    if (-not $Preserved) { return 'private_continuity_review_required' }
    if (-not $BootChanged) { return 'windows_restart_not_proven' }
    if (-not $Budget) { return 'monthly_budget_not_ready' }
    if (-not $Connected) { return 'session_not_verified' }
    if (-not $Active) { return 'state_preserved_operation_paused' }
    return 'active_after_windows_restart_observed'
}

if ($LibraryOnly) { return }
if ($env:OS -ne 'Windows_NT') { throw 'run_on_the_acer_windows_account' }
$root = Join-Path $env:LOCALAPPDATA 'RJStudioLiviaAcer'
$marker = Join-Path $root 'owner-v1.txt'
if (-not (Test-Path -LiteralPath $marker) -or
    (Get-Content -LiteralPath $marker -Raw).Trim() -ne 'livia-acer-preparation-v1') {
    throw 'owned_base_required_run_the_same_Preparar_Acer_first'
}
$entries = @(Get-ChildItem -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
    Get-ItemProperty | Where-Object { $_.DistributionName -eq 'Livia-Acer' })
if ($entries.Count -ne 1 -or
    ([string]$entries[0].BasePath).Replace('\\?\', '').TrimEnd('\') -ne (Join-Path $root 'WSL')) {
    throw 'owned_distribution_not_verified'
}
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
$nativeReference = Join-Path $root 'continuity-before-windows-restart.json'
$arguments = @('-d','Livia-Acer','-u','root','--','/opt/rj-livia/venv/bin/python',
    '-m','rj_studio_ai.acer_continuity',$Action,'--state','/opt/rj-livia/console',
    '--reference','/opt/rj-livia/continuity-before-restart.json')
if ($Action -eq 'reference') {
    if (Test-Path -LiteralPath $nativeReference) { throw 'existing_reference_preserved_review_it_first' }
    $raw = & wsl.exe @arguments
    if ($LASTEXITCODE -ne 0) { throw 'private_reference_not_created' }
    $value = ($raw -join "`n") | ConvertFrom-Json
    if ($value.reference_saved -ne $true) { throw 'private_reference_not_verified' }
    @{ Format=1; WindowsBoot=$boot } | ConvertTo-Json |
        Set-Content -LiteralPath $nativeReference -Encoding UTF8
    Write-Output 'Referencia privada registrada. Nenhum servico foi iniciado ou ativado.'
    exit 0
}
if (-not (Test-Path -LiteralPath $nativeReference)) { throw 'pre_restart_reference_required' }
$previous = Get-Content -LiteralPath $nativeReference -Raw | ConvertFrom-Json
$raw = & wsl.exe @arguments --check-services
if ($LASTEXITCODE -ne 0) {
    $decision = 'private_continuity_review_required'
} else {
    $value = ($raw -join "`n") | ConvertFrom-Json
    $decision = Get-LiviaContinuityDecision ($previous.WindowsBoot -ne $boot) `
        ($value.preserved -eq $true) ($value.connected -eq $true) `
        ($value.active -eq $true) ($value.monthly_budget_available -eq $true)
}
$lines = @('LIVIA - CONTINUIDADE DO ACER', '', 'Etapa: windows_restart_validation',
    ('Resultado: ' + $decision), '',
    'Somente verificacao. Nao houve ativacao, reenvio ou limpeza de bloqueios.',
    'Este resultado nao comprova funcionamento antes do login do Windows.',
    'Cole este resumo no chat. Nao envie bancos, sessao, chaves ou logs privados.')
$lines | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'Resultado-Continuidade.txt') -Encoding UTF8
$lines | ForEach-Object { Write-Output $_ }

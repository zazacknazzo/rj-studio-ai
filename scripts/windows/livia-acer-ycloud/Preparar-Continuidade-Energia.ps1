# Preview by default. Apply only after reviewing the production rollout.
[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference = 'Stop'

Write-Output 'Proposta na tomada: sem suspensão/hibernação por inatividade; fechar a tampa mantém a operação.'
Write-Output 'Configurações de bateria são preservadas.'
& powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE
& powercfg /query SCHEME_CURRENT SUB_SLEEP HIBERNATEIDLE
& powercfg /qh SCHEME_CURRENT SUB_BUTTONS LIDACTION
if (-not $Apply) { return }

& powercfg /change standby-timeout-ac 0
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível ajustar a suspensão na tomada.' }
& powercfg /change hibernate-timeout-ac 0
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível ajustar a hibernação na tomada.' }
& powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível ajustar o fechamento da tampa na tomada.' }
& powercfg /setactive SCHEME_CURRENT
if ($LASTEXITCODE -ne 0) { throw 'Não foi possível aplicar o plano de energia.' }
Write-Output 'Plano aplicado. Conferindo os valores reais:'
& powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE
& powercfg /query SCHEME_CURRENT SUB_SLEEP HIBERNATEIDLE
& powercfg /qh SCHEME_CURRENT SUB_BUTTONS LIDACTION

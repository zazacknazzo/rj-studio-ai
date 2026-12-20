$ErrorActionPreference = 'Stop'
$tokens=$null; $errors=$null
[System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $PSScriptRoot 'Verificar-Continuidade.ps1'),[ref]$tokens,[ref]$errors) | Out-Null
if ($errors.Count) { throw ($errors | Out-String) }
. (Join-Path $PSScriptRoot 'Verificar-Continuidade.ps1') -LibraryOnly
$cases = @(
    @($true,$true,$true,$true,$true,'active_after_windows_restart_observed'),
    @($false,$true,$true,$true,$true,'windows_restart_not_proven'),
    @($true,$false,$true,$true,$true,'private_continuity_review_required'),
    @($true,$true,$true,$true,$false,'monthly_budget_not_ready'),
    @($true,$true,$false,$true,$true,'session_not_verified'),
    @($true,$true,$true,$false,$true,'state_preserved_operation_paused')
)
foreach ($case in $cases) {
    $result = Get-LiviaContinuityDecision $case[0] $case[1] $case[2] $case[3] $case[4]
    if ($result -ne $case[5]) { throw 'false_continuity_claim' }
}
Write-Output 'Parser e 6 casos de continuidade passaram; nenhum boot Windows foi simulado como prova real.'

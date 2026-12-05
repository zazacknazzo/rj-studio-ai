$ErrorActionPreference = 'Stop'
$folder = $PSScriptRoot
foreach ($file in @('Preparar-Acer.ps1','Habilitar-WSL.ps1')) {
    $tokens=$null; $errors=$null
    [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $folder $file),[ref]$tokens,[ref]$errors) | Out-Null
    if ($errors.Count) { throw ($errors | Out-String) }
}
. (Join-Path $folder 'Preparar-Acer.ps1') -LibraryOnly
if ((Get-LiviaBaseDecision 19045 3.9 171 $true) -ne 'can_prepare_with_memory_caution') { throw 'Actual Acer report incorrectly rejected' }
foreach ($scenario in @(@(19045,2,171,$true),@(18362,3.9,171,$true),@(19045,3.9,5,$true),@(19045,3.9,171,$false))) {
    if ((Get-LiviaBaseDecision @scenario) -eq 'can_prepare_with_memory_caution') { throw 'Invalid hardware accepted' }
}
if ((Get-LiviaProfileDecision @() $false $false $false) -ne 'create_dedicated_distribution') { throw 'Fresh profile rejected' }
if ((Get-LiviaProfileDecision @('Personal') $false $false $false) -ne 'existing_wsl_review_required') { throw 'Personal WSL configuration not protected' }
if ((Get-LiviaProfileDecision @() $false $false $true) -ne 'existing_wsl_review_required') { throw 'Global configuration not protected' }
foreach ($scenario in @(@($false,$false),@($true,$false),@($false,$true))) {
    if ((Get-LiviaProfileDecision @('Livia-Acer') $scenario[0] $scenario[1] $true) -ne 'existing_distribution_not_owned') { throw 'Unowned distribution can be modified' }
}
if ((Get-LiviaProfileDecision @('Livia-Acer') $true $true $true) -ne 'reuse_owned_distribution') { throw 'Owned preparation cannot resume' }
function wsl.exe {
    param([Parameter(ValueFromRemainingArguments=$true)][string[]]$CapturedArgs)
    $script:CapturedWslArgs=$CapturedArgs
    $global:LASTEXITCODE=0
}
Invoke-LiviaWsl -CommandArgs @('--import','Livia-Acer','C:\Folder With Spaces\WSL','C:\Folder With Spaces\ubuntu.tar.gz','--version','2')
if ($script:CapturedWslArgs.Count -ne 6 -or $script:CapturedWslArgs[2] -ne 'C:\Folder With Spaces\WSL') { throw 'WSL arguments lost or split' }
Write-Output 'Parser, 12 casos de hardware/propriedade e argumentos com espacos passaram.'

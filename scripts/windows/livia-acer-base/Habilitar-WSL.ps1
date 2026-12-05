$ErrorActionPreference = 'Stop'
try {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { exit 5 }
    $restart = $false
    foreach ($name in @('Microsoft-Windows-Subsystem-Linux', 'VirtualMachinePlatform')) {
        $feature = Get-WindowsOptionalFeature -Online -FeatureName $name
        if ($feature.State -eq 'EnablePending') { $restart = $true }
        elseif ($feature.State -ne 'Enabled') {
            $enabled = Enable-WindowsOptionalFeature -Online -FeatureName $name -All -NoRestart
            if ($enabled.RestartNeeded) { $restart = $true }
        }
    }
    if ($restart) { exit 3010 }
    & wsl.exe --update
    if ($LASTEXITCODE -ne 0) { exit 6 }
    exit 0
} catch {
    Write-Host 'Nao consegui preparar os componentes WSL. O estado da Livia no Mac deve ser conferido separadamente.'
    exit 7
}

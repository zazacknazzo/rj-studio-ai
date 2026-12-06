$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($identity.IsSystem -or -not [Environment]::Is64BitProcess) {
    throw 'execute_as_original_windows_user_x64'
}
$root = Join-Path $env:LOCALAPPDATA 'RJStudioLiviaAcer'
$marker = Join-Path $root 'owner-v1.txt'
if (-not (Test-Path -LiteralPath $marker -PathType Leaf) -or
    (Get-Content -LiteralPath $marker -Raw).Trim() -cne 'livia-acer-preparation-v1') {
    throw 'owned_distribution_marker_required'
}
$entries = @(Get-ChildItem -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
    Get-ItemProperty | Where-Object { $_.DistributionName -eq 'Livia-Acer' })
$install = Join-Path $root 'WSL'
if ($entries.Count -ne 1 -or $entries[0].Version -ne 2 -or
    ([string]$entries[0].BasePath).Replace('\\?\', '').TrimEnd('\') -ne $install.TrimEnd('\')) {
    throw 'owned_wsl2_distribution_required'
}

$name = 'RJStudio-Livia-Acer-WSL'
$description = 'RJStudioLiviaAcer preparation v1 - WSL keepalive after original user login'
$executable = Join-Path $env:windir 'System32\wsl.exe'
$arguments = '-d Livia-Acer -u livia --exec flock -n /home/livia/.local/share/rj-studio/private/wsl-keepalive.lock sleep infinity'
$sid = $identity.User.Value
$existing = Get-ScheduledTask -TaskName $name -TaskPath '\' -ErrorAction SilentlyContinue
if ($existing) {
    $taskOwner = $existing.Principal.UserId
    if ($taskOwner -notmatch '^S-1-') {
        $taskOwner = ([Security.Principal.NTAccount]::new($taskOwner)).Translate([Security.Principal.SecurityIdentifier]).Value
    }
    if ($existing.Description -cne $description -or $existing.Actions.Count -ne 1 -or
        $existing.Actions[0].Execute -ine $executable -or
        $existing.Actions[0].Arguments -cne $arguments -or
        $taskOwner -ne $sid) {
        throw 'existing_scheduled_task_requires_review'
    }
} else {
    $action = New-ScheduledTaskAction -Execute $executable -Argument $arguments
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $sid
    $principal = New-ScheduledTaskPrincipal -UserId $sid -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew -StartWhenAvailable
    Register-ScheduledTask -TaskName $name -TaskPath '\' -Description $description `
        -Action $action -Trigger $trigger -Principal $principal -Settings $settings | Out-Null
}
Start-ScheduledTask -TaskName $name -TaskPath '\'
Write-Output 'Inicio apos login registrado. O backend inicia pausado.'

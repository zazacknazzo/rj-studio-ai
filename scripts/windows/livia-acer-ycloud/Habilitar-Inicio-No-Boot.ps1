$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'administrator_required_for_s4u_registration'
}
$root = Join-Path $env:LOCALAPPDATA 'RJStudioLiviaAcer'
$marker = Join-Path $root 'owner-v1.txt'
if (-not (Test-Path -LiteralPath $marker -PathType Leaf) -or
    (Get-Content -LiteralPath $marker -Raw).Trim() -cne 'livia-acer-preparation-v1') {
    throw 'original_user_and_owned_distribution_required'
}
$entries = @(Get-ChildItem -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' |
    Get-ItemProperty | Where-Object { $_.DistributionName -eq 'Livia-Acer' })
if ($entries.Count -ne 1 -or $entries[0].Version -ne 2 -or
    ([string]$entries[0].BasePath).Replace('\\?\', '').TrimEnd('\') -ne (Join-Path $root 'WSL').TrimEnd('\')) {
    throw 'owned_wsl2_distribution_required'
}
$name = 'RJStudio-Livia-Acer-WSL'
$task = Get-ScheduledTask -TaskName $name -TaskPath '\'
$taskOwner = $task.Principal.UserId
if ($taskOwner -notmatch '^S-1-') {
    $taskOwner = ([Security.Principal.NTAccount]::new($taskOwner)).Translate([Security.Principal.SecurityIdentifier]).Value
}
$arguments = '-d Livia-Acer -u livia --exec flock -n /home/livia/.local/share/rj-studio/private/wsl-keepalive.lock sleep infinity'
if ($task.Description -cne 'RJStudioLiviaAcer preparation v1 - WSL keepalive after original user login' -or
    $task.Actions.Count -ne 1 -or
    $task.Actions[0].Execute -ine (Join-Path $env:windir 'System32\wsl.exe') -or
    $task.Actions[0].Arguments -cne $arguments -or
    $taskOwner -ne $identity.User.Value) {
    throw 'existing_task_does_not_belong_to_original_user'
}
$backup = Join-Path $root 'scheduled-task-before-s4u.xml'
if (-not (Test-Path -LiteralPath $backup)) {
    $xml = Export-ScheduledTask -TaskName $name -TaskPath '\'
    $stream = [IO.File]::Open($backup, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($xml)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
}
$sid = $identity.User.Value
$startup = New-ScheduledTaskTrigger -AtStartup
$startup.Delay = 'PT30S'
$batch = New-ScheduledTaskPrincipal -UserId $sid -LogonType S4U -RunLevel Limited
# One startup trigger makes the boot independent of interactive sign-in.
# A second logon trigger can start the same task first (including ARSO), then
# make the startup request return 0x800710E0 under IgnoreNew.
Set-ScheduledTask -TaskName $name -TaskPath '\' -Principal $batch -Trigger $startup | Out-Null
Write-Output 'Tarefa configurada somente para boot, usando S4U da conta original.'
Write-Output 'Valide a partida fria do WSL e depois um reinicio real do Windows.'

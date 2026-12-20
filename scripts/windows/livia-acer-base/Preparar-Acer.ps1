param([switch]$LibraryOnly)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function Get-LiviaBaseDecision {
    param($Build, $RamGB, $FreeDiskGB, $Os64Bit)
    if ($Os64Bit -ne $true) { return 'windows_64_required' }
    if ($null -eq $Build -or $Build -lt 19041) { return 'windows_update_required' }
    if ($null -eq $RamGB -or $RamGB -lt 3.5) { return 'hardware_review_required' }
    if ($null -eq $FreeDiskGB -or $FreeDiskGB -lt 20) { return 'disk_space_required' }
    return 'can_prepare_with_memory_caution'
}

function Get-LiviaProfileDecision {
    param([string[]]$Names, [bool]$MarkerExists, [bool]$PathMatches, [bool]$HasExistingConfig)
    if ($Names -contains 'Livia-Acer') {
        if (-not $MarkerExists -or -not $PathMatches) { return 'existing_distribution_not_owned' }
        return 'reuse_owned_distribution'
    }
    if ($HasExistingConfig -or $Names.Count -gt 0) { return 'existing_wsl_review_required' }
    return 'create_dedicated_distribution'
}

function Invoke-LiviaWsl {
    param([string[]]$CommandArgs)
    & wsl.exe @CommandArgs
    if ($LASTEXITCODE -ne 0) { throw 'wsl_command_failed' }
}

if ($LibraryOnly) { return }
if ($env:OS -ne 'Windows_NT') {
    Write-Host 'Execute Preparar-Acer.cmd no Acer com Windows.'
    exit 2
}

$report = [ordered]@{
    FormatVersion = 1
    Stage = 'preflight'
    Status = 'not_started'
    WindowsBuild = $null
    RamUsableGB = $null
    FreeDiskGB = $null
    ExistingWindowsPreserved = $true
    WhatsAppActivated = $false
    MigrationCompleted = $false
    MonthlyBudgetConfigured = $false
    NextStep = ''
}

function Save-LiviaReport {
    $report.CheckedAt = (Get-Date).ToString('o')
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'Resultado-Preparacao.json') -Encoding UTF8
    $lines = @('LIVIA - PREPARACAO DO ACER', '', ('Etapa: ' + $report.Stage), ('Resultado: ' + $report.Status),
        ('Windows build: ' + $report.WindowsBuild), ('RAM utilizavel (GB): ' + $report.RamUsableGB),
        ('Espaco livre (GB): ' + $report.FreeDiskGB), '', ('Proximo passo: ' + $report.NextStep), '',
        'O Windows foi preservado. O estado do atendimento no Mac deve ser conferido separadamente.',
        'Este pacote nao transfere sessao, chaves, historico ou mensagens.',
        'O orcamento mensal de R$ 50 e a operacao automatica ainda nao foram configurados.',
        'Cole este resumo no chat. Nao precisa enviar o log inteiro.')
    $lines | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'Resultado-Preparacao.txt') -Encoding UTF8
    $lines | ForEach-Object { Write-Host $_ }
}

function Stop-LiviaPreparation {
    param([string]$Status, [string]$Next)
    $report.Status = $Status
    $report.NextStep = $Next
    Save-LiviaReport
    exit 0
}


try {
    Write-Host '[1/4] Conferindo o Acer e preservando o Windows...'
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $computer = Get-CimInstance -ClassName Win32_ComputerSystem
    $cpu = Get-CimInstance -ClassName Win32_Processor | Select-Object -First 1
    $drive = $env:SystemDrive
    if ($drive -notmatch '^[A-Za-z]:$') { throw 'system_drive_unknown' }
    $disk = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$drive'"
    $report.WindowsBuild = [int]$os.BuildNumber
    $report.RamUsableGB = [math]::Round([double]$computer.TotalPhysicalMemory / 1GB, 1)
    $report.FreeDiskGB = [math]::Round([double]$disk.FreeSpace / 1GB, 1)
    $decision = Get-LiviaBaseDecision $report.WindowsBuild $report.RamUsableGB $report.FreeDiskGB ([Environment]::Is64BitOperatingSystem)
    if ($decision -ne 'can_prepare_with_memory_caution') {
        Stop-LiviaPreparation $decision 'Cole este resultado no chat antes de instalar.'
    }
    if ([int]$cpu.Architecture -ne 9) { Stop-LiviaPreparation 'x64_required' 'Este pacote foi preparado para o Acer x64 informado.' }
    if ($computer.HypervisorPresent -ne $true -and $cpu.VirtualizationFirmwareEnabled -ne $true) {
        Stop-LiviaPreparation 'virtualization_not_confirmed' 'Cole este resultado no chat para verificar a virtualizacao.'
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    if ($identity.User.Value -eq 'S-1-5-18') { throw 'run_as_normal_windows_user' }

    $root = Join-Path $env:LOCALAPPDATA 'RJStudioLiviaAcer'
    $install = Join-Path $root 'WSL'
    $marker = Join-Path $root 'owner-v1.txt'
    $globalConfig = Join-Path $env:USERPROFILE '.wslconfig'
    $registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
    $entries = @()
    if (Test-Path -LiteralPath $registry) {
        $entries = @(Get-ChildItem -LiteralPath $registry | Get-ItemProperty)
    }
    $names = @($entries | ForEach-Object { [string]$_.DistributionName })
    $ours = $false
    $markerOk = (Test-Path -LiteralPath $marker) -and ((Get-Content -LiteralPath $marker -Raw).Trim() -eq 'livia-acer-preparation-v1')
    if ($names -contains 'Livia-Acer') {
        $registeredEntries = @($entries | Where-Object { $_.DistributionName -eq 'Livia-Acer' })
        if ($registeredEntries.Count -eq 1) {
            $registered = ([string]$registeredEntries[0].BasePath).Replace('\\?\', '').TrimEnd('\')
            $ours = $registered -eq $install.TrimEnd('\')
        }
    }
    $distroDecision = Get-LiviaProfileDecision $names $markerOk $ours (Test-Path -LiteralPath $globalConfig)
    if ($distroDecision -in @('existing_distribution_not_owned', 'existing_wsl_review_required')) {
        Stop-LiviaPreparation $distroDecision 'Ja existe configuracao WSL. Ela foi preservada; cole este resumo no chat para ajustar sem sobrescrever.'
    }

    Write-Host '[2/4] Habilitando e atualizando WSL 2. O Windows pode pedir permissao de administrador.'
    $report.Stage = 'windows_wsl'
    $helper = Join-Path $PSScriptRoot 'Habilitar-WSL.ps1'
    $arguments = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + $helper + '"'
    $process = Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments -Verb RunAs -Wait -PassThru
    if ($process.ExitCode -eq 3010) {
        Stop-LiviaPreparation 'restart_required' 'Salve seu trabalho, reinicie o Acer e abra Preparar-Acer.cmd novamente. O pacote nao reinicia sozinho.'
    }
    if ($process.ExitCode -ne 0) { throw 'wsl_feature_setup_failed' }
    Invoke-LiviaWsl -CommandArgs @('--version')

    Write-Host '[3/4] Preparando um Linux separado, sem trocar o Windows...'
    $report.Stage = 'dedicated_distribution'
    if ($distroDecision -eq 'create_dedicated_distribution') {
        New-Item -ItemType Directory -Path $root -Force | Out-Null
        'livia-acer-preparation-v1' | Set-Content -LiteralPath $marker -Encoding ASCII
        $archive = Join-Path $root 'ubuntu-noble-wsl-amd64.rootfs.tar.gz'
        $expectedHash = '8251e27ffff381a4af5f41dcb94d867de3e0d9774a9241908ab34555d99315ea'
        if (-not (Test-Path -LiteralPath $archive) -or (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Write-Host 'Baixando Ubuntu oficial, cerca de 340 MB. Aguarde...'
            Invoke-WebRequest -UseBasicParsing -Uri 'https://cloud-images.ubuntu.com/wsl/releases/24.04/20240423/ubuntu-noble-wsl-amd64-wsl.rootfs.tar.gz' -OutFile $archive
        }
        if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) { throw 'ubuntu_checksum_mismatch' }
        New-Item -ItemType Directory -Path $install -Force | Out-Null
        Invoke-LiviaWsl -CommandArgs @('--import', 'Livia-Acer', $install, $archive, '--version', '2')
        if (Test-Path -LiteralPath $globalConfig) { throw 'wsl_config_changed_during_preparation' }
        @('[wsl2]', 'memory=2GB', 'processors=2', 'swap=2GB', 'guiApplications=false') | Set-Content -LiteralPath $globalConfig -Encoding ASCII
        'livia-acer-preparation-v1' | Set-Content -LiteralPath (Join-Path $root 'owns-wslconfig-v1.txt') -Encoding ASCII
    }

    Write-Host '[4/4] Instalando Docker Engine dentro do Linux, sem Docker Desktop...'
    $report.Stage = 'docker_engine'
    $script = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'preparar-linux.sh')).Replace("`r`n", "`n")
    $OutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $script | & wsl.exe -d Livia-Acer -u root -- bash -c "tr -d '\r' | bash"
    if ($LASTEXITCODE -ne 0) { throw 'linux_preparation_failed' }
    Invoke-LiviaWsl -CommandArgs @('--terminate', 'Livia-Acer')
    Invoke-LiviaWsl -CommandArgs @('-d', 'Livia-Acer', '-u', 'root', '--', 'systemctl', 'enable', '--now', 'docker')
    Invoke-LiviaWsl -CommandArgs @('-d', 'Livia-Acer', '-u', 'root', '--', 'docker', 'version', '--format', '{{.Server.Version}}')
    Invoke-LiviaWsl -CommandArgs @('-d', 'Livia-Acer', '-u', 'root', '--', 'docker', 'compose', 'version', '--short')
    $report.Stage = 'base_ready'
    Stop-LiviaPreparation 'base_prepared_not_activated' 'Cole Resultado-Preparacao.txt no chat. Vamos testar recursos e preparar a migracao antes de ativar o WhatsApp.'
} catch {
    $report.Status = 'needs_review'
    $report.NextStep = 'A preparacao parou nesta etapa, sem apagar dados. Cole Resultado-Preparacao.txt e a ultima mensagem de erro no chat.'
    Write-Host ('A preparacao parou: ' + $_.Exception.Message)
    Save-LiviaReport
    exit 1
}

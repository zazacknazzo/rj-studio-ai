param(
    [Parameter(Mandatory=$true)][string]$UbuntuArchive
)

. (Join-Path $PSScriptRoot '../livia-acer-base/Preparar-Acer.ps1') -LibraryOnly

if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitProcess -or
    $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'windows_x64_required'
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if ($identity.IsSystem -or $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'run_as_original_non_elevated_windows_user'
}

# Check the completed Windows stage without invoking the elevated installer.
Invoke-LiviaWsl -CommandArgs @('--version')
Invoke-LiviaWsl -CommandArgs @('--status')

$root = Join-Path $env:LOCALAPPDATA 'RJStudioLiviaAcer'
$install = Join-Path $root 'WSL'
$marker = Join-Path $root 'owner-v1.txt'
$globalConfig = Join-Path $env:USERPROFILE '.wslconfig'
$owner = 'livia-acer-preparation-v1'
foreach ($path in @($root, $install, $marker)) {
    $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'livia_acer_reparse_point_requires_review'
    }
}

$registry = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss'
$entries = @()
if (Test-Path -LiteralPath $registry) {
    $entries = @(Get-ChildItem -LiteralPath $registry | Get-ItemProperty |
        Where-Object { $_.PSObject.Properties['DistributionName'] })
}
$dedicated = @($entries | Where-Object { $_.DistributionName -eq 'Livia-Acer' })
$markerOk = (Test-Path -LiteralPath $marker -PathType Leaf) -and
    ((Get-Content -LiteralPath $marker -Raw).Trim() -ceq $owner)
$pathMatches = $false
if ($dedicated.Count -eq 1) {
    $registeredPath = ([string]$dedicated[0].BasePath).Replace('\\?\', '').TrimEnd('\')
    $pathMatches = $registeredPath -eq $install.TrimEnd('\')
}
$decision = Get-LiviaProfileDecision @($entries | ForEach-Object { $_.DistributionName }) `
    $markerOk $pathMatches (Test-Path -LiteralPath $globalConfig)
if ($decision -eq 'reuse_owned_distribution') {
    if ($dedicated[0].Version -ne 2 -or -not (Test-Path -LiteralPath $install -PathType Container)) {
        throw 'owned_distribution_is_not_wsl2_or_directory_missing'
    }
} elseif ($decision -eq 'create_dedicated_distribution') {
    $archive = Get-Item -LiteralPath $UbuntuArchive
    if ($archive.PSIsContainer -or (Get-FileHash -LiteralPath $archive.FullName -Algorithm SHA256).Hash -ine
        '8251e27ffff381a4af5f41dcb94d867de3e0d9774a9241908ab34555d99315ea') {
        throw 'ubuntu_checksum_mismatch'
    }
    if (Test-Path -LiteralPath $root) {
        if (-not $markerOk -or
            ((Test-Path -LiteralPath $install) -and
                (-not (Test-Path -LiteralPath $install -PathType Container) -or
                    @(Get-ChildItem -LiteralPath $install -Force).Count))) {
            throw 'existing_livia_acer_files_require_review'
        }
    } else {
        New-Item -ItemType Directory -Path $root | Out-Null
        $ownerStream = [IO.File]::Open($marker, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try {
            $bytes = [Text.Encoding]::ASCII.GetBytes($owner)
            $ownerStream.Write($bytes, 0, $bytes.Length)
        } finally { $ownerStream.Dispose() }
    }
    if (-not (Test-Path -LiteralPath $install)) {
        New-Item -ItemType Directory -Path $install | Out-Null
    }
    Invoke-LiviaWsl -CommandArgs @('--import', 'Livia-Acer', $install, $archive.FullName, '--version', '2')
} else {
    throw $decision
}

# Check the guest after import or reuse, using only read-only commands.
$guest = @(Invoke-LiviaWsl -CommandArgs @('-d', 'Livia-Acer', '--exec', 'cat', '/etc/os-release'))
$guest = $guest | ForEach-Object { $_.Replace([string][char]0, '').Trim() }
if ($guest -notcontains 'ID=ubuntu' -or $guest -notcontains 'VERSION_ID="24.04"') {
    throw 'unexpected_livia_acer_guest'
}
$kernel = [string](Invoke-LiviaWsl -CommandArgs @('-d', 'Livia-Acer', '--exec', 'uname', '-r'))
if ($kernel -notmatch 'WSL2') { throw 'wsl2_kernel_not_verified' }
Write-Output 'Livia-Acer: Ubuntu 24.04 iniciou com kernel WSL2. Base YCloud pronta para receber Python.'

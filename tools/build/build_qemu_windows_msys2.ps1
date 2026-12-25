<#
.SYNOPSIS
Build the matched cxd90045 QEMU natively on Windows using MSYS2 UCRT64 (no WSL required).
#>
param(
    [string]$Msys2Root = 'C:\msys64',
    [switch]$SkipPacman,
    [string]$OutputDir = 'work/qemu-bin'
)
$ErrorActionPreference = 'Stop'

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$bashExe = Join-Path $Msys2Root 'usr\bin\bash.exe'
if (-not (Test-Path -LiteralPath $bashExe)) {
    throw "MSYS2 not found at '$Msys2Root'. Install MSYS2 from https://www.msys2.org/ (default C:\msys64) or pass -Msys2Root."
}

$env:MSYSTEM = 'UCRT64'
$env:CHERE_INVOKING = '1'
$env:MSYS2_PATH_TYPE = 'inherit'

if (-not $SkipPacman) {
    $packages = @(
        'git', 'make', 'pkgconf', 'python',
        'mingw-w64-ucrt-x86_64-gcc',
        'mingw-w64-ucrt-x86_64-glib2',
        'mingw-w64-ucrt-x86_64-pixman',
        'mingw-w64-ucrt-x86_64-libmad',
        'mingw-w64-ucrt-x86_64-libjpeg-turbo',
        'mingw-w64-ucrt-x86_64-dtc',
        'mingw-w64-ucrt-x86_64-zstd',
        'mingw-w64-ucrt-x86_64-bzip2',
        'mingw-w64-ucrt-x86_64-dlfcn'
    ) -join ' '
    & $bashExe -lc "pacman -S --needed --noconfirm $packages"
    if ($LASTEXITCODE -ne 0) { throw "MSYS2 pacman dependency installation failed (exit $LASTEXITCODE)." }
}

$posixRoot = (& $bashExe -lc "cygpath -u '$($repoRoot -replace "'", "'\''")'").Trim()
if ($LASTEXITCODE -ne 0 -or -not $posixRoot) { throw 'Failed to convert repository path for MSYS2.' }

& $bashExe -lc "cd '$posixRoot' && bash tools/build/build_qemu.sh"
if ($LASTEXITCODE -ne 0) { throw "QEMU build failed inside MSYS2 UCRT64 (exit $LASTEXITCODE)." }

$builtExe = Join-Path $repoRoot 'work\qemu\build\arm-softmmu\qemu-system-arm.exe'
if (-not (Test-Path -LiteralPath $builtExe)) {
    throw "Expected QEMU executable missing: $builtExe"
}

$stageDir = if ([IO.Path]::IsPathRooted($OutputDir)) { $OutputDir } else { Join-Path $repoRoot $OutputDir }
New-Item -ItemType Directory -Force -Path $stageDir | Out-Null
$posixStage = (& $bashExe -lc "cygpath -u '$($stageDir -replace "'", "'\''")'").Trim()

& $bashExe -lc "cd '$posixRoot' && cp work/qemu/build/arm-softmmu/qemu-system-arm.exe '$posixStage/' && cp licenses/qemu-GPL-2.0.txt '$posixStage/COPYING' && ldd work/qemu/build/arm-softmmu/qemu-system-arm.exe | awk '/\/ucrt64\/bin\// {print `$3}' | sort -u | xargs -r -I{} cp -u {} '$posixStage/'"
if ($LASTEXITCODE -ne 0) { throw "Failed to collect runtime DLLs into $stageDir (exit $LASTEXITCODE)." }

$stagedExe = Join-Path $stageDir 'qemu-system-arm.exe'
$helpOut = (& $stagedExe -machine help) -join "`n"
if ($LASTEXITCODE -ne 0 -or ($helpOut -notmatch 'cxd90045')) {
    throw 'Staged qemu-system-arm.exe failed cxd90045 machine smoke check.'
}

Write-Output "Windows QEMU ready (self-contained with runtime DLLs): $stagedExe"

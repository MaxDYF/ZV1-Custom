$ErrorActionPreference = 'Stop'
$driverScript = Join-Path $PSScriptRoot 'set_camera_usb_driver.ps1'
$projectDir = Split-Path -Parent $PSScriptRoot
$restoreFailed = $false
foreach ($cameraId in @('0336', '0C1A')) {
    if (Test-Path -LiteralPath (Join-Path $projectDir "logs/driver-state-$cameraId.json")) {
        try {
            & (Get-Command pwsh).Source -NoProfile -ExecutionPolicy Bypass -File $driverScript -Action restore -CameraPid $cameraId
            if ($LASTEXITCODE -ne 0) { $restoreFailed = $true }
        } catch {
            $restoreFailed = $true
            Write-Warning "Restore failed for $cameraId : $($_.Exception.Message)"
        }
    }
}
if ($restoreFailed) { exit 1 }
exit 0

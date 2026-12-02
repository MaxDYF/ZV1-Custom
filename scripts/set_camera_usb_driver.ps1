param(
    [Parameter(Mandatory=$true)] [ValidateSet('install', 'restore')] [string]$Action,
    [Parameter(Mandatory=$true)] [ValidateSet('0C1A', '0336', '02A9')] [string]$CameraPid,
    [ValidateSet('pnputil', 'wdi')] [string]$InstallMethod = 'pnputil'
)
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
$transcriptStarted = $false
function Invoke-BoundedDriverCommand([string]$Executable, [string[]]$Arguments,
    [ValidateRange(10, 60000)] [int]$WaitMilliseconds = 60000) {
    # --timeout in libwdi only bounds pending-install waiting. Bound the actual
    # child separately, and retain the outer recovery process on failure.
    $startInfo = [Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $Executable
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    foreach ($argument in $Arguments) { $startInfo.ArgumentList.Add($argument) }
    $child = [Diagnostics.Process]::new()
    $child.StartInfo = $startInfo
    try {
        if (-not $child.Start()) { throw 'Driver command failed to start.' }
        Write-Output "Driver child PID=$($child.Id) executable=$Executable"
        $stdout = $child.StandardOutput.ReadToEndAsync()
        $stderr = $child.StandardError.ReadToEndAsync()
        if (-not $child.WaitForExit($WaitMilliseconds)) {
            $child.Kill($true)
            if (-not $child.WaitForExit(10000)) { throw 'Driver child not reaped; recovery state retained.' }
            throw "Driver command exceeded $WaitMilliseconds milliseconds; cancelled owned process tree. Driver restoration must be verified separately."
        }
        # Output completion is bounded too; inherited pipe handles must not
        # turn a successful process exit into another indefinite wait.
        if (-not [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]@($stdout, $stderr), 10000)) {
            throw 'Driver output did not close; recovery state retained.'
        }
        Write-Output $stdout.Result
        Write-Output $stderr.Result
        if ($child.ExitCode -notin @(0, 3010)) { throw "Driver command failed: $($child.ExitCode)" }
    } finally {
        $child.Dispose()
    }
}
try {
    Start-Transcript -Path (Join-Path $projectDir 'logs/usb-driver-admin.log') -Append
    $transcriptStarted = $true
} catch {
    if ($Action -ne 'restore') { throw }
    Write-Warning 'Transcript unavailable; attempting driver recovery anyway.'
}
try {
    $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Administrator required.' }
    $statePath = Join-Path $projectDir "logs/driver-state-$CameraPid.json"
    if ($Action -eq 'install') {
        if (Test-Path -LiteralPath $statePath) { throw 'A driver state file already exists; restore it first.' }
        $devices = @(Get-PnpDevice -PresentOnly | Where-Object InstanceId -match "^USB\\VID_054C&PID_$CameraPid\\")
        if ($devices.Count -ne 1) { throw "Expected one camera; found $($devices.Count)." }
        $device = $devices[0]
        # A failed property query must never be recorded as "no old driver".
        $originalInf = (Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName DEVPKEY_Device_DriverInfPath -ErrorAction Stop).Data
        $originalService = (Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName DEVPKEY_Device_Service -ErrorAction Stop).Data
        if ($CameraPid -eq '0C1A' -and ($originalInf -ne 'usbstor.inf' -or $originalService -ne 'USBSTOR')) {
            throw 'Expected the original ZV-1 mass-storage driver before installation.'
        }
        $publishedBefore = @(Get-ChildItem -LiteralPath (Join-Path $env:SystemRoot 'INF') -Filter 'oem*.inf' -File | ForEach-Object Name)
        $state = [ordered]@{
            instance_id = $device.InstanceId
            original_inf = $originalInf
            original_service = $originalService
            generated_inf = "sony-zv1-$CameraPid.inf"
            installed_inf = $null
            ownership_ambiguous = $false
            ownership_schema = 2
            published_infs_before = $publishedBefore
        }
        $state | ConvertTo-Json | Set-Content -Encoding utf8 $statePath
        $destination = Join-Path $projectDir "tools/wdi/driver-$CameraPid"
        $previousGeneratedInf = Join-Path $destination $state.generated_inf
        if (Test-Path -LiteralPath $previousGeneratedInf) {
            $previousHash = (Get-FileHash -LiteralPath $previousGeneratedInf -Algorithm SHA256).Hash
            foreach ($publishedName in $publishedBefore) {
                if ((Get-FileHash -LiteralPath (Join-Path (Join-Path $env:SystemRoot 'INF') $publishedName) -Algorithm SHA256).Hash -eq $previousHash) {
                    throw 'An identical driver package predates this session; refusing installation.'
                }
            }
        }
        $driverArguments = @('--vid', '0x054C', '--pid', "0x$CameraPid", '--type', '1',
            '--name', 'Sony ZV-1 Research', '--manufacturer', 'Sony', '--inf', $state.generated_inf,
            '--dest', $destination, '--log', '1', '--timeout', '60000')
        if ($InstallMethod -eq 'pnputil') { $driverArguments += '--extract' }
        try {
            Invoke-BoundedDriverCommand (Join-Path $projectDir 'tools/wdi/x64/wdi-simple.exe') $driverArguments
            if ($InstallMethod -eq 'pnputil') {
                Invoke-BoundedDriverCommand (Join-Path $env:SystemRoot 'System32/pnputil.exe') @('/add-driver', (Join-Path $destination $state.generated_inf), '/install')
            }
            $currentService = (Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName DEVPKEY_Device_Service -ErrorAction SilentlyContinue).Data
            if ($currentService -ne 'libusb0') { throw 'Installation returned, but active libusb0 driver is not verified.' }
        } finally {
            $state.installed_inf = (Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName DEVPKEY_Device_DriverInfPath -ErrorAction SilentlyContinue).Data
            # PnPUtil can stage an owned package without selecting it. Track
            # that exact package too, so the recovery path removes it.
            $generatedInfPath = Join-Path $destination $state.generated_inf
            if (Test-Path -LiteralPath $generatedInfPath) {
                $generatedHash = (Get-FileHash -LiteralPath $generatedInfPath -Algorithm SHA256).Hash
                $publishedMatches = @(Get-ChildItem -LiteralPath (Join-Path $env:SystemRoot 'INF') -Filter 'oem*.inf' -File |
                    Where-Object { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash -eq $generatedHash })
                if ($publishedMatches.Count -eq 1 -and $publishedMatches[0].Name -notin $publishedBefore) { $state.installed_inf = $publishedMatches[0].Name }
                if ($publishedMatches.Count -gt 1 -or @($publishedMatches | Where-Object Name -in $publishedBefore).Count) {
                    $state.ownership_ambiguous = $true
                    $state | ConvertTo-Json | Set-Content -Encoding utf8 $statePath
                    throw 'Multiple byte-identical published packages; recovery ownership is ambiguous.'
                }
            }
            $state | ConvertTo-Json | Set-Content -Encoding utf8 $statePath
        }
        Write-Output ($state | ConvertTo-Json)
    } else {
        if (-not (Test-Path -LiteralPath $statePath)) { throw 'No recorded installation to restore.' }
        $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
        if ($state.ownership_ambiguous) { throw 'Recorded package ownership is ambiguous; recovery state retained.' }
        if (-not $state.installed_inf) {
            $currentInf = (Get-PnpDeviceProperty -InstanceId $state.instance_id -KeyName DEVPKEY_Device_DriverInfPath -ErrorAction SilentlyContinue).Data
            if ($currentInf -and $currentInf -ne $state.original_inf) {
                $state.installed_inf = $currentInf
            }
        }
        if ($state.installed_inf -and $state.installed_inf -ne $state.original_inf) {
            if ($state.installed_inf -notmatch '^oem\d+\.inf$') { throw 'Unexpected driver package name.' }
            if ($state.ownership_schema -eq 2 -and $state.installed_inf -in $state.published_infs_before) {
                throw 'Published package predates this session; refusing removal.'
            }
            $infPath = Join-Path (Join-Path $env:SystemRoot 'INF') $state.installed_inf
            if (Test-Path -LiteralPath $infPath) {
                $content = Get-Content -LiteralPath $infPath -Raw
                if ($content -notmatch "VID_054C&PID_$CameraPid" -or $content -notmatch 'libusb0') { throw 'Driver package does not match this camera installation.' }
                $generatedInf = Join-Path $projectDir "tools/wdi/driver-$CameraPid/sony-zv1-$CameraPid.inf"
                if (-not (Test-Path -LiteralPath $generatedInf)) { throw 'Local generated INF unavailable; cannot verify ownership of installed package.' }
                if ((Get-FileHash -LiteralPath $generatedInf -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $infPath -Algorithm SHA256).Hash) {
                    throw 'Installed INF differs from locally generated package; refusing removal.'
                }
                Invoke-BoundedDriverCommand (Join-Path $env:SystemRoot 'System32/pnputil.exe') @('/delete-driver', $state.installed_inf, '/uninstall')
                if (Test-Path -LiteralPath $infPath) { throw 'Owned published INF remains after removal; recovery state retained.' }
            }
        }
        $catalog = Join-Path $projectDir "tools/wdi/driver-$CameraPid/sony-zv1-$CameraPid.cat"
        if (Test-Path -LiteralPath $catalog) {
            $certificate = (Get-AuthenticodeSignature -LiteralPath $catalog).SignerCertificate
            if ($certificate -and $certificate.Subject -eq "CN=USB\VID_054C&PID_$CameraPid (libwdi autogenerated)") {
                foreach ($store in @('Root', 'TrustedPublisher')) {
                    $certificatePath = "Cert:\LocalMachine\$store\$($certificate.Thumbprint)"
                    if (Test-Path -LiteralPath $certificatePath) {
                        Remove-Item -LiteralPath $certificatePath
                        Write-Output "Removed generated $store certificate $($certificate.Thumbprint)."
                    }
                }
            }
        }
        $activeVerified = $false
        for ($attempt = 0; $attempt -lt 20; $attempt++) {
            $presentDevice = Get-PnpDevice -PresentOnly -InstanceId $state.instance_id -ErrorAction SilentlyContinue
            if ($presentDevice) {
                $activeInf = (Get-PnpDeviceProperty -InstanceId $state.instance_id -KeyName DEVPKEY_Device_DriverInfPath -ErrorAction SilentlyContinue).Data
                $activeService = (Get-PnpDeviceProperty -InstanceId $state.instance_id -KeyName DEVPKEY_Device_Service -ErrorAction SilentlyContinue).Data
                if ($activeInf -eq $state.original_inf -and $activeService -eq $state.original_service) { $activeVerified = $true; break }
            } elseif (-not $state.original_inf -and -not $state.original_service) {
                # The service-mode device originally had no driver and may disappear.
                $activeVerified = $true
                break
            }
            Start-Sleep -Milliseconds 250
        }
        if (-not $activeVerified) { throw 'Driver package removal finished, but original active driver is not verified; keeping recovery state.' }
        Write-Output 'Driver package restoration and original driver state verified.'
        Move-Item -LiteralPath $statePath -Destination "$statePath.restored" -Force
    }
} catch {
    Write-Output $_
    if ($transcriptStarted) { try { Stop-Transcript } catch { Write-Warning 'Unable to close transcript.' } }
    exit 1
}
if ($transcriptStarted) { try { Stop-Transcript } catch { Write-Warning 'Unable to close transcript.' } }
exit 0

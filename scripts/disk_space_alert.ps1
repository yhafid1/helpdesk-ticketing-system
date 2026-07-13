<#
.SYNOPSIS
    disk_space_alert.ps1 - Checks disk usage on Windows fixed drives and
    alerts if any volume is at/above a usage threshold.

.DESCRIPTION
    This is the Windows/PowerShell counterpart to disk_space_alert.sh. Tier-1
    techs run this on a workstation or server when a user reports "my C: drive
    is full" or the machine is running slow -- low disk space is one of the
    most common root causes of general performance tickets.

.PARAMETER ThresholdPercent
    Percent-used threshold that triggers an ALERT line. Defaults to 80.

.EXAMPLE
    .\disk_space_alert.ps1
    .\disk_space_alert.ps1 -ThresholdPercent 90

.NOTES
    Read-only script. Does not require admin rights to run (Get-Volume /
    Get-PSDrive are available to standard users for local drives).
#>

param(
    [int]$ThresholdPercent = 80
)

Write-Host "== Disk Space Alert Check ==" -ForegroundColor Cyan
Write-Host "Threshold: $ThresholdPercent%"
Write-Host "Timestamp: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host ""

$alertCount = 0

# Get-Volume works on both Windows 10/11 and Windows Server; filter out
# volumes with no drive letter (recovery partitions, etc.) and zero size.
$volumes = Get-Volume | Where-Object { $_.DriveLetter -and $_.Size -gt 0 }

if (-not $volumes) {
    Write-Warning "No volumes found via Get-Volume. Falling back to Get-PSDrive."
    $volumes = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null } | ForEach-Object {
        [PSCustomObject]@{
            DriveLetter   = $_.Name
            Size          = $_.Used + $_.Free
            SizeRemaining = $_.Free
        }
    }
}

foreach ($vol in $volumes) {
    $sizeGB = [math]::Round($vol.Size / 1GB, 2)
    $freeGB = [math]::Round($vol.SizeRemaining / 1GB, 2)
    $usedGB = [math]::Round($sizeGB - $freeGB, 2)
    $pctUsed = if ($vol.Size -gt 0) { [math]::Round((($vol.Size - $vol.SizeRemaining) / $vol.Size) * 100, 1) } else { 0 }

    $line = "{0}: {1}% used ({2} GB used / {3} GB total, {4} GB free)" -f `
        "$($vol.DriveLetter):", $pctUsed, $usedGB, $sizeGB, $freeGB

    if ($pctUsed -ge $ThresholdPercent) {
        Write-Host "ALERT  $line" -ForegroundColor Red
        $alertCount++
    } else {
        Write-Host "OK     $line" -ForegroundColor Green
    }
}

Write-Host ""
if ($alertCount -gt 0) {
    Write-Host "RESULT: $alertCount volume(s) at or above $ThresholdPercent% threshold." -ForegroundColor Yellow
    exit 1
} else {
    Write-Host "RESULT: All volumes under $ThresholdPercent% threshold." -ForegroundColor Green
    exit 0
}
